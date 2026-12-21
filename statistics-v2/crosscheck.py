import sys,math
from interpret import linear
from stats_engine import *
from run import compare,prepare
from scipy import stats
import scipy
print(scipy.__version__,np.__version__)
rng=np.random.default_rng(931)
for n in (5,13,40):
    x=rng.normal(size=n);y=rng.normal(1,4,n+3);z=rng.exponential(size=n+7)
    r=contrast(x,y,.05)
    t=stats.ttest_ind(x,y,equal_var=False)
    assert np.allclose([r["t"],r["df"],r["p"],*r["ci"]],[t.statistic,t.df,t.pvalue,*t.confidence_interval()])
    w=welch([x,y,z]);ref=stats.f_oneway(x,y,z,equal_var=False)
    assert np.allclose([w["F"],w["p"]],ref)
    a=contrast(x,y[:n],.05,True);ref=stats.ttest_rel(x,y[:n])
    assert np.allclose([a["t"],a["p"]],ref)
    b=contrast(y,x,.05)
    assert np.allclose(r["ci"],-np.array(b["ci"])[::-1])
assert describe([0,0,1,2,3,1000])["iqr_flags"]==[5]
assert compare([{"x":"01"},{"x":"01"}],[{"x":1}],["x"],["x"])["only_primary"]==1
assert compare([{"x":"01"}],[{"x":1}],["x"],[])["only_primary"]==1
v,info=prepare([{"x":i} for i in [0,"-999","ND",1,1000,"nan"]],dict(mode="describe",columns=["x"]),dict(units={"x":"mg"},missing={"x":{"-999":"absent","ND":"not detected"}},bounds={"x":[0,10]}))
assert v[0].tolist()==[0,1] and info["flow"]["incomplete"]==4
print("Unequal variances, n, CI direction, paired, extreme, missing, numeric vs ID and multiset checks passed")

for n in [150,178,1030]:
    x=rng.normal(size=n);z=rng.normal(size=n)
    y=3+2*x-.8*z+rng.normal(size=n)*(1+abs(x))
    fit=linear([y,x,z],['y','x','z'],.05)
    A=np.column_stack((np.ones(n),x,z))
    D=np.linalg.inv(A.T@A)
    beta=D@A.T@y
    h=np.sum((A@D)*A,axis=1)
    v=((y-A@beta)/(1-h))**2
    se=np.sqrt(np.diag(D@(A.T@(A*v[:,None]))@D))
    assert np.allclose([r['se'] for r in fit['coefficients']],se)
    assert np.allclose([r['estimate'] for r in fit['coefficients']],beta)
    try:linear([y,x,x],['y','x','copy'],.05)
    except ValueError:pass
    else:raise AssertionError("collinearity")
print('HC3 covariance and rank checks passed')
