"""Derive a compact review sheet only from computed results."""
import numpy as np
from scipy import stats
import math

def linear(data,columns,alpha):
    # Complete cases, response first. HC3 covariance for independent observations.
    y,*predictors=data
    X=np.column_stack([np.ones(len(y)),*predictors])
    n,k=X.shape
    if n<=k+1 or np.linalg.matrix_rank(X)<k or np.ptp(y)==0:raise ValueError("insufficient residual df, constant outcome or singular design")
    q,r=np.linalg.qr(X,mode='reduced')
    h=(q*q).sum(axis=1)
    if max(h)>=1-1e-9:raise ValueError("unit leverage; HC3 undefined")
    inv=np.linalg.solve(r,q.T)
    beta=inv@y
    residual=y-X@beta
    if np.linalg.norm(residual)<1e-12*np.linalg.norm(y):raise ValueError("perfect fit")
    se=np.linalg.norm(inv*(residual/(1-h)),axis=1)
    if np.any(se<=0):raise ValueError("degenerate HC3 SE")
    df=n-k
    t=beta/se
    p=2*stats.t.sf(abs(t),df)
    half=stats.t.ppf(1-alpha/2,df)*se
    coefs=[dict(term=name,estimate=b,se=s,t=v,p=prob,ci=[b-w,b+w]) for name,b,s,v,prob,w in zip(['intercept']+columns[1:],beta,se,t,p,half)]
    # Independent SVD cross-check of coefficients.
    if not np.allclose(np.linalg.lstsq(X,y,rcond=None)[0],beta,rtol=1e-7,atol=1e-9):raise ValueError("unstable fit")
    return dict(method="OLS HC3, approximate t",df=df,n=n,p=p[1],primary=columns[1],coefficients=coefs,
                r2=1-residual@residual/np.sum((y-y.mean())**2),condition=np.linalg.cond(X),
                max_leverage=max(h),leverage_positions_1based=(np.flatnonzero(h>2*k/n)+1).tolist(),
                residual_shapiro_p=stats.shapiro(residual).pvalue if n<=5000 else None)

def brief(report,c):
    a=report['alpha']
    def num(x):return 'NA' if x is None else f'{x:.5g}'
    def ci(x):return '区间不可估' if x is None else '['+', '.join(map(num,x))+']'
    def prob(x):return '<1e-300' if x==0 else '='+num(x)
    lines=['# '+str(c['case_id']),f'源记录 {report["input"]["n"]}。区间水平 {(1-a)*100:g}%。总体或主要假设按预设族 Holm 校正。区间默认逐项计算。']
    for i,row in enumerate(report['jobs'],1):
        j=row['plan'];m=j['mode'];cols=j['columns'];u=c['units'].get(cols[0],'') if cols else ''
        lines.extend(['',f'## {i}. '+str(j.get('question',m+' / '+', '.join(cols))),str(j.get('basis','描述统计')),str(row.get('flow',{}))])
        if row['status']!='computed':
            lines.append('暂停解释，需复核 '+row.get('error',''));continue
        for level,variables in row['summary'].items():
            for name,v in variables.items():
                lines.append(f"- {level} · {name} ({c['units'][name]}) n={v['n']}，均值 {num(v['mean'])}，SD {num(v['sd'])}，中位数 {num(v['median'])}，四分位数 {ci([v['q1'],v['q3']])}，IQR 标记 {len(v['iqr_records'])} 项，保留。")
        if 'figure' in row:lines.append('!['+str(i)+']('+row['figure']+')')
        if 'test' not in row:continue
        t=row['test'];p=t['family_holm_p']
        lines.append(f"{t['method']}，原始 p{prob(t['p'])}，族内 Holm p{prob(p)}。"+('在设定水平下有统计证据。' if p<=a else '证据不足，不能据此断言等效。'))
        if m=='linear':
            z=t['coefficients'][1]
            lines.append(f"其他入模变量固定，{cols[1]} 每增加 1 {c['units'][cols[1]]}，{cols[0]} 条件均值的估计变化为 {num(z['estimate'])} {u}，HC3 区间 {ci(z['ci'])}，样本内 R²={num(t['r2'])}。仅首个斜率为预设主检验，检查杠杆值与残差。")
        elif m in ('spearman','pearson'):
            lines.append('相关系数 '+num(t.get('r',t.get('rho')))+'，区间 '+ci(t.get('fisher_ci',t.get('interval',{}).get('ci'))))
        elif m=='paired':
            lines.append(f"{cols[0]} − {cols[1]} 配对均差 {num(t['estimate'])} {u}，区间 {ci(t['ci'])}，dz={num(t['dz'])}。")
        else:
            if 'F' in t:lines.append(f"F({num(t['df1'])}, {num(t['df2'])})={num(t['F'])}，描述性 η²={num(t['eta2_descriptive'])}。")
            if 'H' in t:lines.append('Kruskal–Wallis H='+num(t['H'])+'，分布差异不必然是中位数差异。')
            for z in t['comparisons']:
                effect=('Cliff δ '+num(z['cliffs_delta'])+' '+ci(z['delta_interval']['ci']) if m=='rank' else '均差 '+num(z['estimate'])+' '+u+' '+ci(z['ci']))
                lines.append(f"- {z['first']} 相对 {z['second']}，{effect}，本任务两两 Holm p{prob(z['holm_p'])}。")
        if row['warnings']:lines.append('计算警告 '+str(row['warnings']))
    lines.extend(['','完整诊断、逐行去向、精确数值见 report.json。完整案例可能存在选择偏差。统计证据不等于实际重要性或因果效应。'])
    return '\n\n'.join(lines)