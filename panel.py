"""Joint audit for static CSV and SQLite snapshots. Nothing is inferred from dataset names."""
import csv,json,math,sqlite3,sys,statistics as st,platform
from pathlib import Path
from collections import Counter,defaultdict
from contextlib import closing
from itertools import combinations
from xml.etree import ElementTree as ET
from html import escape
from analysis_steps import ingest,normalize
from flow import run,write,encode,sha

def ranks(a):
    order=sorted(range(len(a)),key=a.__getitem__)
    r=[0]*len(a)
    i=0
    while i<len(a):
        j=i+1
        while j<len(a) and a[order[j]]==a[order[i]]:j+=1
        for k in order[i:j]:r[k]=(i+1+j)/2
        i=j
    return r

def corr(a,b):
    if len(a)<3 or min(a)==max(a) or min(b)==max(b):return None
    r=st.correlation(a,b)

    ma,mb=st.mean(a),st.mean(b)
    u=[v-ma for v in a];v=[w-mb for w in b]
    check=math.fsum(i*j for i,j in zip(u,v))/(math.hypot(*u)*math.hypot(*v))
    if not math.isclose(check,r,abs_tol=1e-10):raise ArithmeticError('unstable correlation')
    return r

def scatter(p,x,y,a,b,ids):
    root=ET.Element('svg',xmlns='http://www.w3.org/2000/svg',viewBox='0 0 800 490')
    def add(tag,**kw):return ET.SubElement(root,tag,{k.replace('_','-'):str(v) for k,v in kw.items()})
    def label(i,j,t,anchor='middle',**kw):
        add('text',x=i,y=j,font_size=15,font_family='sans-serif',fill='#163550',text_anchor=anchor,**kw).text=t
    add('rect',width=800,height=490,fill='white')
    label(100,26,'Paired observations   n = '+str(len(ids)),'start')
    label(440,478,x)
    label(22,235,y,transform='rotate(-90 22 235)')
    def scale(values,start,length):
        lo,hi=min(values),max(values)
        pad=(hi-lo)*.05 or max(1,abs(lo)*.05)
        lo-=pad;hi+=pad
        ticks=[lo+(hi-lo)*i/4 for i in range(5)]
        if len(set(format(t,'.5g') for t in ticks))<5:raise ValueError('rescale axis')
        for i,t in enumerate(ticks):
            pos=start+length*i/4
            if length>0:
                add('line',x1=pos,x2=pos,y1=50,y2=420,stroke='#dbe6eb')
                label(pos,445,format(t,'.5g'))
            else:
                add('line',y1=pos,y2=pos,x1=120,x2=755,stroke='#dbe6eb')
                label(111,pos+5,format(t,'.5g'),'end')
        return lambda t:start+length*(t-lo)/(hi-lo)
    X=scale(a,120,635);Y=scale(b,420,-370)
    for i,j,k in zip(a,b,ids):
        point=add('circle',cx=X(i),cy=Y(j),r=3,fill='#006f79',opacity=.48,id='r'+str(k))
        ET.SubElement(point,'title').text=f'Record {k}: {i}, {j}'
    write(p,ET.tostring(root,encoding='utf-8'))
    pts=ET.parse(p).findall('.//{*}circle')
    if len(pts)!=len(ids) or any(t.get('id')!='r'+str(k) or float(t.get('cx'))!=X(i) or float(t.get('cy'))!=Y(j) for t,i,j,k in zip(pts,a,b,ids)):
        raise ValueError('scatter mismatch')

def panel(plan,d):
    root=plan.parent
    if d.exists() and any(d.iterdir()):raise ValueError('use a fresh panel directory')
    d.mkdir(parents=True,exist_ok=True)
    state=dict(status='running',stage='plan',python=platform.python_version(),completed=[])
    def save():write(d/'panel_status.json',encode(state))
    save()
    try:
        c=json.loads(plan.read_text(encoding='utf-8-sig'))
        state['case_id']=c['case_id']
        src=c['source'];mirror=c.get('mirror')
        metrics=c['metrics'];keys=list(metrics)
        if not 1<=len(keys)<=30 or any(not k.strip() for k in keys):raise ValueError('1..30 named metrics')
        if not c['basis'].strip() or not c['case_id']:raise ValueError('basis and case_id required')
        write(d/'panel.json',encode(c))
        for f in ['analysis_steps.py','panel.py','flow.py']:write(d/f,Path(__file__).with_name(f).read_bytes())
        def digest(s):return sha((root/s['file']).read_bytes())
        def read(s,side):
            state['stage']='read '+side
            h=digest(s);raw=ingest(root,s)
            if digest(s)!=h:raise ValueError('input changed')
            state[side]=dict(sha256=h,columns=raw['names'],n=len(raw['rows']),query=raw['sql'])
            if 'table' in s:
                with closing(sqlite3.connect((root/s['file']).resolve().as_uri()+'?mode=ro',uri=True)) as db:
                    table='"'+s['table'].replace('"','""')+'"'
                    state[side]['schema']=db.execute('pragma table_info('+table+')').fetchall()
                    if db.execute('select count(*) from '+table).fetchone()[0]!=len(raw['rows']):raise ValueError('SQL count')
            write(d/(side+'.json'),encode(raw))
            save()
            state['stage']='map '+side
            cols={};plans={}
            names=[s['columns'][k] for k in keys]+[s[k] for k in ('group','id') if k in s]
            if len(set(names))!=len(names):raise ValueError('aliased fields')
            for key,m in metrics.items():
                fields={k:s[k] for k in ('group','id') if k in s}
                fields['value']=s['columns'][key]
                cfg=dict(case_id=c['case_id'],basis=c['basis'],measure=key,unit=m['unit'],
                    fields=fields,file=s['file'],duplicates=c.get('duplicates','keep'),
                    factor=s.get('factors',{}).get(key,1),missing={**s.get('missing',{}),'value':m.get('missing',[])})
                for k in ('delimiter','table'):
                    if k in s:cfg[k]=s[k]
                if 'bounds' in m:cfg['bounds']=m['bounds']
                cols[key]=normalize(raw,cfg);plans[key]=cfg
            tuples=defaultdict(list)
            for i,row in enumerate(cols[keys[0]]):
                def token(r):return (r['value'],r.get('invalid_token'),r['reason'])
                tuples[(row.get('id'),row['group'],*(token(cols[k][i]) for k in keys))].append(i+1)
            return cols,plans,tuples
        cols,plans,t=read(src,'source')
        if mirror:
            if any((k in src)!=(k in mirror) for k in ('id','group')):raise ValueError('role disagreement')
            _,_,u=read(mirror,'mirror')
            state['stage']='joint reconciliation'
            diff=[dict(values=k,source=t.get(k,[]),mirror=u.get(k,[])) for k in dict.fromkeys([*t,*u]) if len(t.get(k,[]))!=len(u.get(k,[]))]
            write(d/'differences.json',encode(diff))
            if diff:raise ValueError('joint mismatch: see differences.json')
        state['repeated_projections']=sum(len(v)-1 for v in t.values())
        lines=['# '+escape(str(c['case_id'])),escape(c['basis']),f"Source n = {state['source']['n']}. "+('Joint mirror check passed.' if mirror else 'No mirror supplied.'),
               'Flags retained. Each endpoint has its own denominator. Points show medians and lines span Q1 to Q3.']
        summary={};pairs=[]
        with closing(sqlite3.connect(':memory:')) as db:
            sql='select g,count(*),avg(v),min(v),max(v) from eligible group by g'
            state['check_sql']=sql
            db.execute('create table eligible(g text,v real)')
            for i,k in enumerate(keys):
                tag='m%02d'%i;state['stage']=tag
                cfg=plans[k].copy();cfg['file']=str((root/src['file']).resolve())
                p=d/(tag+'.json');write(p,encode(cfg))
                rows=cols[k];groups=defaultdict(Counter)
                for r in rows:groups[r['group']][r['reason'] or 'included']+=1
                attr=[dict(group=g,counts=dict(v)) for g,v in groups.items()]
                summary[k]=dict(unit=cfg['unit'],flow=attr,path=tag)
                if not any(not r['reason'] for r in rows):
                    summary[k].update(error='no eligible values',path=None)
                    write(d/(tag+'_excluded.json'),encode(rows))
                    lines.append(escape(k)+': no eligible values.');continue
                s=run(p,d/tag)
                if json.loads((d/tag/'raw.json').read_bytes())['primary']!=json.loads((d/'source.json').read_bytes()):raise ValueError('snapshot drift')
                db.execute('delete from eligible')
                db.executemany('insert into eligible values(?,?)',[(r['group'],r['value']) for r in rows if not r['reason']])
                checks=db.execute(sql).fetchall()
                if len(checks)!=len(s['groups']):raise ValueError('group coverage')
                lines.extend(['## '+escape(k)+' ('+escape(cfg['unit'])+')',f'![Median and IQR]({tag}/figure.svg)'])
                for g,n,avg,lo,hi in checks:
                    z=s['groups'][g]
                    if (n,lo,hi)!=(z['n'],z['min'],z['max']) or not math.isclose(avg,z['mean'],abs_tol=1e-10):raise ValueError('SQL discrepancy')
                    lines.append(f"{escape(g)}: {n}/{sum(groups[g].values())} included, mean {z['mean']:.6g}, median {z['median']:.6g}, IQR [{z['q1']:.6g}, {z['q3']:.6g}]. [Details]({tag}/report.md)")
                summary[k]['groups']=s['groups']
                state['completed'].append(tag);save()
        state['stage']='paired analysis'
        for index,(x,y) in enumerate(c.get('pairs',[])):
            if x==y:raise ValueError('identical endpoints')
            grouped=defaultdict(list);grouped[None]=[]
            for a,b in zip(cols[x],cols[y]):
                if a['record']!=b['record']:raise ValueError('row drift')
                if not a['reason'] and not b['reason']:
                    entry=(a['record'],a['value'],b['value'])
                    grouped[None].append(entry)
                    if 'group' in src:grouped[a['group']].append(entry)
            for g,items in grouped.items():
                ids,A,B=zip(*items) if items else ([],[],[])
                r=corr(A,B);rho=corr(ranks(A),ranks(B))
                z=dict(x=x,y=y,group=g,n=len(ids),records=ids,pearson=r,spearman=rho)
                if r is None:z['uncertainty']='n<3 or constant'
                lines.append(f"{escape(x)} × {escape(y)}, {('pooled' if g is None else 'group '+escape(g))}, n={len(ids)}, Pearson r={r}, Spearman rho={rho}. "+z.get('uncertainty',''))
                if g is None and items:
                    z['plot']=f'pair{index}.svg'
                    scatter(d/z['plot'],x+' ('+metrics[x]['unit']+')',y+' ('+metrics[y]['unit']+')',A,B,ids)
                    lines.append('![Pooled complete pairs]('+z['plot']+')')
                pairs.append(z)
            signed=[v['pearson'] for v in pairs if v['x']==x and v['y']==y and v['group'] is not None and v['pearson'] is not None]
            if signed and min(signed)<0<max(signed):
                lines.append('Within-group correlations have opposite signs. Inspect sample sizes and group structure before interpreting the pooled estimate.')
        lines.append('Pairwise complete observations only. Ties use average ranks. Group composition and missingness may distort pooled associations. No causal or significance claims.')
        for side in ('source','mirror'):
            if side in c and digest(c[side])!=state[side]['sha256']:raise ValueError('source changed')
        write(d/'summary.json',encode(dict(case_id=c['case_id'],metrics=summary,pairs=pairs)))
        write(d/'report.md','\n\n'.join(lines).encode())
        state['status']='partial' if any('error' in v for v in summary.values()) or any(z['pearson'] is None for z in pairs) else 'verified'
        state['files']={p.relative_to(d).as_posix():sha(p.read_bytes()) for p in d.rglob('*') if p.is_file() and p.name!='panel_status.json'}
        save()
    except Exception as e:
        state.update(status='failed',error=str(e));save();raise
if __name__=='__main__':panel(Path(sys.argv[1]),Path(sys.argv[2]))
