"""Explicit mapping; no automatic imputation or inference."""
import csv,sqlite3,math,statistics as st
from collections import Counter,defaultdict
from contextlib import closing
from decimal import Decimal

def ingest(root,c):
    p=(root/c['file']).resolve()
    sql=None
    if 'table' in c:
        with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as db:
            t=c['table']
            if not db.execute("select 1 from sqlite_master where type='table' and name=?",(t,)).fetchone():
                raise ValueError('unknown table '+t)
            sql='SELECT * FROM "'+t.replace('"','""')+'"'
            cur=db.execute(sql)
            names=[d[0] for d in cur.description]
            rows=cur.fetchall()
    else:
        with p.open(encoding='utf-8-sig',newline='') as f:
            it=csv.reader(f,delimiter=c.get('delimiter',','),strict=True)
            names=next(it,[])
            rows=list(it)
    if not names or any(not n.strip() for n in names) or not rows or len(names)!=len(set(names)) or any(len(r)!=len(names) for r in rows):
        raise ValueError('empty, ragged or duplicate headers')
    return dict(sql=sql,names=names,rows=[dict(zip(names,r)) for r in rows])

def normalize(raw,c):
    fields=c['fields']
    if 'bounds' in c:
        b=c['bounds']
        if len(b)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) for x in b) or b[0]>b[1]:
            raise ValueError('invalid bounds')
    for k,v in c.get('missing',{}).items():
        if k not in fields or not isinstance(v,list) or not all(isinstance(a,str) for a in v):
            raise ValueError('missing codes require lists of strings')
    if not {'value'}<=fields.keys() or set(fields)-{'id','value','group'} or len(set(fields.values()))!=len(fields):
        raise ValueError('map distinct id/group/value columns')
    if not set(fields.values())<=set(raw['names']):raise ValueError('unknown field: '+str(raw['names']))
    if not c.get('unit') or not c.get('basis'):raise ValueError('declare unit and observation basis')
    factor=Decimal(str(c.get('factor',1)))
    if factor<=0 or not factor.is_finite():raise ValueError('invalid unit factor')
    policy=c.get('duplicates','keep')
    if policy not in ('keep','exact_first') or (policy=='exact_first' and 'id' not in fields):
        raise ValueError('dedup requires verified ID')
    seen={};out=[];rep={};miss=c.get('missing',{})
    for i,r in enumerate(raw['rows'],1):
        item=dict(record=i,flags=[],reason=None)
        for k,v in fields.items():
            s='' if r[v] is None else str(r[v]).strip()
            item[k]=None if s=='' or s in miss.get(k,[]) else s
            if item[k] is None:item['flags'].append('missing_'+k)
        item.setdefault('group','All')
        signature=tuple(r.values())
        if signature in rep:
            item['flags'].append('exact_repeat');item['repeat_of']=rep[signature]
        else:rep[signature]=i
        key=item.get('id')
        if key is not None:
            if key in seen:
                if seen[key]!=signature:
                    if policy=='exact_first':raise ValueError('conflicting ID at row '+str(i))
                    item['flags'].append('repeated_id')
                elif policy=='exact_first':item['reason']='duplicate'
            else:seen[key]=signature
        if item['value'] is not None:
            try:
                x=float(Decimal(item['value'])*factor)
                if not math.isfinite(x):raise ValueError()
                item['value']=x
                if 'bounds' in c and not c['bounds'][0]<=x<=c['bounds'][1]:
                    item['flags'].append('outside_dictionary')
            except (ArithmeticError,ValueError):
                item['invalid_token']=item['value'];item['value']=None;item['flags'].append('invalid_number')
        if not item['reason']:item['reason']=next((s for s in item['flags'] if s not in ('exact_repeat','repeated_id')),None)
        out.append(item)
    return out

def prepare(raw,c):
    rows=normalize(raw['primary'],c)
    if 'mirror' in raw:
        other=normalize(raw['mirror'],{**c,**c['mirror']})
        def counts(rs):
            return Counter((r.get('id'),r['group'],r['value'],r.get('invalid_token'),r['reason']) for r in rs)
        if counts(rows)!=counts(other):raise ValueError('mirror mismatch: reconcile fields, multiplicities or units')
    return dict(rows=rows,flow=dict(Counter(r['reason'] or 'included' for r in rows)),
                flags=dict(Counter(f for r in rows for f in r['flags'])))

def summarize(clean,c):
    groups=defaultdict(list)
    for r in clean['rows']:
        if not r['reason']:groups[r['group']].append(r)
    if not groups:raise ValueError('no eligible observations')
    levels=c.get('levels',sorted(groups))
    if sorted(levels)!=sorted(groups):raise ValueError('check missing or unexpected levels')
    stats={};arrays=[]
    for g in levels:
        rows=groups[g];v=[r['value'] for r in rows];arrays.append(v)
        q1,med,q3=st.quantiles(v,n=4,method='inclusive') if len(v)>1 else [v[0]]*3
        w=1.5*(q3-q1)
        flagged=[r['record'] for r in rows if not q1-w<=r['value']<=q3+w] if len(v)>=4 else []
        sensitivity=[r['value'] for r in rows if r['record'] not in flagged]
        stats[g]=dict(n=len(v),mean=st.mean(v),sd=st.stdev(v) if len(v)>1 else None,
            min=min(v),q1=q1,median=med,q3=q3,max=max(v),iqr_checked=len(v)>=4,
            flagged_retained=flagged,mean_without_flags=st.mean(sensitivity) if sensitivity else None,
            records=[r['record'] for r in rows])
    test=None
    if c.get('method','describe') not in ['describe','welch']:raise ValueError('unknown method')
    if c.get('method')=='welch':
        if not str(c.get('assumptions') or '').strip() or c.get('independent') is not True or len(arrays)<2 or any(len(v)<3 or min(v)==max(v) for v in arrays):
            raise ValueError('verify independent groups, variation, assumptions and n>=3')
        import scipy
        from scipy import stats as s
        import itertools
        pairs=list(itertools.combinations(range(len(levels)),2))
        if len(pairs)>66:raise ValueError('specify planned contrasts')
        tests=[]
        for i,j in pairs:
            a,b=arrays[i],arrays[j]
            t=s.ttest_ind(a,b,equal_var=False)
            ci=t.confidence_interval(confidence_level=1-.05/len(pairs))
            tests.append(dict(first=levels[i],second=levels[j],difference=st.mean(a)-st.mean(b),
                t=float(t.statistic),df=float(t.df),p=float(t.pvalue),family_ci=list(map(float,ci))))
        last=0
        for i,t in enumerate(sorted(tests,key=lambda t:t['p'])):
            last=max(last,min(1,t['p']*(len(tests)-i)));t['holm_p']=last
        test=dict(method='two-sided pairwise Welch, Holm p, Bonferroni family 95% intervals',
                  scipy=scipy.__version__,comparisons=tests)
    return dict(groups=stats,levels=levels,test=test)
