"""Continuous response: estimates, diagnostics, inference. No model selection by p-value."""
import itertools
import numpy as np
from scipy import stats as st

def require(x,msg):
    if not x:raise ValueError(msg)

def describe(x):
    a=np.asarray(x,dtype=float);n=len(a)
    if not n:return {"n":0}
    q=np.percentile(a,[0,25,50,75,100]);iq=q[3]-q[1]
    d=dict(n=n,mean=a.mean(),sd=a.std(ddof=1) if n>1 else None,
           min=q[0],q1=q[1],median=q[2],q3=q[3],max=q[4],iqr=iq,
           iqr_flags=np.flatnonzero((a<q[1]-1.5*iq)|(a>q[3]+1.5*iq)).tolist())
    if np.ptp(a)>0 and 3<=n<=5000:
        w,p=st.shapiro(a);d.update(shapiro_W=w,shapiro_p=p,skew=st.skew(a,bias=False))
    else:d["normality"]="unavailable: constant or n outside 3..5000"
    return d

def holm(p):
    result=[None]*len(p);last=0.
    for j,i in enumerate(sorted(range(len(p)),key=p.__getitem__)):
        last=max(last,min(1.,p[i]*(len(p)-j)));result[i]=last
    return result

def boot(arrays,fn,rng,alpha,B,paired=False):
    vals=[]
    for _ in range(B):
        if paired:
            ix=rng.integers(len(arrays[0]),size=len(arrays[0]))
            xs=[a[ix] for a in arrays]
        else:xs=[rng.choice(a,len(a),replace=True) for a in arrays]
        v=fn(*xs)
        if np.isfinite(v):vals.append(v)
    return dict(method="percentile bootstrap",valid=len(vals),attempted=B,
                ci=np.quantile(vals,[alpha/2,1-alpha/2]).tolist() if len(vals)>=.95*B else None)

def t_result(delta,se,df,alpha):
    require(se>0 and df>0,"undefined standard error or df")
    t=delta/se;half=st.t.ppf(1-alpha/2,df)*se
    return dict(estimate=delta,se=se,t=t,df=df,p=2*st.t.sf(abs(t),df),ci=[delta-half,delta+half])

def contrast(a,b,alpha,paired=False):
    if paired:
        d=a-b
        diagnostic=describe(d)
        r=t_result(d.mean(),d.std(ddof=1)/np.sqrt(len(d)),len(d)-1,alpha)
        r.update(method="paired t",dz=d.mean()/d.std(ddof=1),difference_summary=diagnostic)
    else:
        u,v=a.var(ddof=1)/len(a),b.var(ddof=1)/len(b)
        df=(u+v)**2/(u*u/(len(a)-1)+v*v/(len(b)-1)) if u+v else 0
        r=t_result(a.mean()-b.mean(),np.sqrt(u+v),df,alpha)
        pooled=np.sqrt(((len(a)-1)*a.var(ddof=1)+(len(b)-1)*b.var(ddof=1))/(len(a)+len(b)-2))
        r.update(method="Welch t",cohen_d_pooled=(a.mean()-b.mean())/pooled)
    return r

def eta(*xs):
    m=np.concatenate(xs).mean()
    tot=sum(((x-m)**2).sum() for x in xs)
    return sum(len(x)*(x.mean()-m)**2 for x in xs)/tot if tot else np.nan

def rank_effect(a,b):
    ordered=np.sort(b)
    return (np.searchsorted(ordered,a,"left").sum()+np.searchsorted(ordered,a,"right").sum())/(len(a)*len(b))-1

def welch(xs):
    n=np.array(list(map(len,xs)));k=len(n)
    v=np.array([x.var(ddof=1) for x in xs])
    require(np.all(v>0),"Welch ANOVA requires positive within-group variances")
    w=n/v;m=np.array([x.mean() for x in xs]);center=np.average(m,weights=w)
    z=np.sum((1-w/w.sum())**2/(n-1))/(k*k-1)
    f=np.sum(w*(m-center)**2)/(k-1)/(1+2*(k-2)*z)
    return dict(F=f,df1=k-1,df2=1/(3*z),p=st.f.sf(f,k-1,1/(3*z)))

def analyze(job,data,alpha,B,rng):
    mode=job["mode"]
    xs=[np.asarray(a,dtype=float) for a in data]
    require(all(len(a)>=2 and np.isfinite(a).all() for a in xs),"insufficient finite observations")
    if mode in ("pearson","spearman"):
        a,b=xs
        require(len(a)>=3 and min(np.ptp(a),np.ptp(b))>0,"need >=3 pairs and variation")
        if mode=="pearson":
            s=st.pearsonr(a,b)
            return dict(method=mode,n=len(a),r=s.statistic,p=s.pvalue,df=len(a)-2,
                        fisher_ci=list(s.confidence_interval(1-alpha)) if len(a)>3 else None)
        r,p=st.spearmanr(a,b)
        def rho(x,y):
            if not np.ptp(x) or not np.ptp(y):return np.nan
            return np.corrcoef(st.rankdata(x),st.rankdata(y))[0,1]
        out=dict(method=mode,n=len(a),rho=r,p=p,p_method="asymptotic",interval=boot(xs,rho,rng,alpha,B,True))
        if len(a)<=500:
            x,y=st.rankdata(a),st.rankdata(b);x-=x.mean();y-=y.mean()
            cnt=sum(abs(x@rng.permutation(y))>=abs(x@y)-1e-10 for _ in range(B))
            out.update(p=(cnt+1)/(B+1),p_method="two-sided permutation +1",permutations=B)
        return out
    if mode=="paired":
        require(len(xs)==2 and len(xs[0])==len(xs[1]),"paired requires aligned values")
        r=contrast(*xs,alpha,True)
        r["dz_interval"]=boot([xs[0]-xs[1]],lambda d:d.mean()/d.std(ddof=1) if np.ptp(d) else np.nan,rng,alpha,B)
        return r
    labels=job["levels"];k=len(xs)
    require(k>=2 and len(labels)==k,"bad levels")
    require(mode in ("welch","anova","rank"),"unknown method")
    out=dict(method=mode)
    if all(len(x)>=3 for x in xs) and any(np.ptp(abs(x-np.median(x))) for x in xs):
        w,p=st.levene(*xs,center="median");out.update(brown_forsythe_W=w,brown_forsythe_p=p)
    else:out["variance_check"]="unavailable or degenerate"
    if mode=="rank":
        h,p=st.kruskal(*xs);out.update(H=h,df=k-1,p=p)
        if k==2:
            out["kruskal_p"]=out.pop("p")
    else:
        require(all(np.ptp(x)>0 for x in xs),"constant group: verify design and measurement precision")
        if mode=="anova":
            f,p=st.f_oneway(*xs);out.update(F=f,p=p,df1=k-1,df2=sum(map(len,xs))-k)
        elif k>2:out.update(welch(xs))
        out.update(eta2_descriptive=eta(*xs),eta2_interval=boot(xs,eta,rng,alpha,B))
    pairs=list(itertools.combinations(range(k),2))
    require(len(pairs)<=66,"too many groups, specify planned contrasts separately")
    tests=[]
    for i,j in pairs:
        a,b=xs[i],xs[j]
        if mode=="rank":
            u,p=st.mannwhitneyu(a,b,alternative="two-sided",method="auto")
            r=dict(method="Mann-Whitney auto",U=u,p=p,cliffs_delta=rank_effect(a,b),
                   delta_interval=boot([a,b],rank_effect,rng,alpha,B))
        else:
            r=contrast(a,b,alpha)
            if k==2:
                def cohen(x,y):
                    s=np.sqrt(((len(x)-1)*x.var(ddof=1)+(len(y)-1)*y.var(ddof=1))/(len(x)+len(y)-2))
                    return (x.mean()-y.mean())/s if s else np.nan
                r["d_interval"]=boot([a,b],cohen,rng,alpha,B)
            else:r["bonferroni_ci"]=contrast(a,b,alpha/len(pairs))["ci"]
        r.update(first=labels[i],second=labels[j]);tests.append(r)
    for r,p in zip(tests,holm([r["p"] for r in tests])):r["holm_p"]=p
    out["comparisons"]=tests
    if k==2 and mode!="anova":
        out["p"]=tests[0]["p"]
        out["method"]=tests[0]["method"]
        if mode=="rank":
            out["kruskal_H"]=out.pop("H")
            out["kruskal_df"]=out.pop("df")
    return out
