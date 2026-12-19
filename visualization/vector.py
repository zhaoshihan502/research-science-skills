"""Offline SVG scatter renderer, linear axes only, no external dependencies."""
import json,sys,math,shutil
from pathlib import Path
from xml.etree import ElementTree as ET
from source import load,digest

def render(plan,d):
    c=json.loads(plan.read_text(encoding='utf-8-sig'))
    if c.get('mode','scatter')!='scatter' or any(c.get(x) for x in ['date','xlog','ylog']) or c.get('mm',[170,105])!=[170,105]:
        raise ValueError('use plot.py for other specifications')
    rows,a=load(c,plan.parent)
    groups=sorted({r['group'] for r in rows})
    if len(groups)>4: raise ValueError('split panels')
    root=ET.Element('svg',xmlns='http://www.w3.org/2000/svg',width='170mm',height='105mm',viewBox='0 0 680 420')
    def el(tag,**kw):return ET.SubElement(root,tag,{k.replace('_','-'):str(v) for k,v in kw.items()})
    el('rect',width=680,height=420,fill='white')
    def label(x,y,s,anchor='middle',size=13,maxwidth=420,**kw):
        if sum(1 if ord(i)>127 else .67 for i in s)*size>maxwidth: raise ValueError('long text: shorten or facet '+s)
        el('text',x=x,y=y,font_family='DejaVu Sans, sans-serif',font_size=size,text_anchor=anchor,fill='#182f42',**kw).text=s
    label(24,30,c['title'],'start',18,620,font_weight='bold')
    label(325,400,c['xlabel'])
    label(20,202,c['ylabel'],transform='rotate(-90 20 202)',maxwidth=290)
    bounds={}
    for k in 'xy':
        v=[r[k] for r in rows];lo=min(v);hi=max(v)
        pad=(hi-lo)*.065 or max(abs(lo)*.1,1)
        bounds[k]=[lo-pad,hi+pad]
        if not math.isfinite(hi-lo+2*pad): raise ValueError('rescale units')
    def coord(k,v):
        l,u=bounds[k];t=(v-l)/(u-l)
        return 100+440*t if k=='x' else 349-290*t
    for k in 'xy':
        l,u=bounds[k]
        step=10**math.floor(math.log10((u-l)/5))
        step*=next(m for m in [1,2,2.5,5,10] if m*step>=(u-l)/5)
        ticks=[j*step for j in range(math.ceil(l/step),math.floor(u/step)+1)]
        if len(set(format(v,'.5g') for v in ticks))!=len(ticks):raise ValueError('tick precision')
        for v in ticks:
            z=coord(k,v);x=k=='x'
            el('line',x1=z if x else 100,x2=z if x else 540,y1=59 if x else z,y2=349 if x else z,stroke='#dce3e8')
            label(z if x else 91,370 if x else z+4,format(v,'.5g'),'middle' if x else 'end',12,62)
    el('path',d='M100 59V349H540',fill='none',stroke='#566670')
    marks=[]
    def point(i,x,y,id):
        shape=['M-4 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0','M-4 -4h8v8h-8Z','M0 -5L5 4H-5Z','M0 -5L5 0L0 5L-5 0Z'][i]
        el('path',id=id,transform=f'translate({x:.6f} {y:.6f})',d=shape,fill=['#125582','#bd4c11','#007760','#79376d'][i],opacity='.78',stroke='white',stroke_width='.45')
    for i,g in enumerate(groups):
        point(i,563,74+26*i,'series'+str(i))
        label(574,78+26*i,g,'start',12,100)
    for r in rows:
        x,y=[coord(k,r[k]) for k in 'xy'];uid='row'+str(r['record'])
        point(groups.index(r['group']),x,y,uid)
        marks.append([uid,x,y])
    d.mkdir(parents=True)
    svg=d/'figure.svg'
    ET.ElementTree(root).write(svg,encoding='utf-8')
    nodes={e.get('id'):e for e in ET.parse(svg).iter() if e.get('id')}
    for r,(uid,x,y) in zip(rows,marks):
        X,Y=map(float,nodes[uid].get('transform')[10:-1].split())
        for k,t in [('x',(X-100)/440),('y',(349-Y)/290)]:
            l,u=bounds[k]
            if not 0<=t<=1 or abs(t-(r[k]-l)/(u-l))>1e-8:raise ValueError('coordinate discrepancy')
    for f in ['source.py','vector.py']:shutil.copyfile(Path(__file__).with_name(f),d/f)
    cap=f"{c['title']}. {c['ylabel']} vs {c['xlabel']}. Linear scales. One point per valid pair, overlap possible. Group: {c.get('group','none')}. n={len(rows)}/{a['total']}; excluded {len(a['rejected'])}; exact repeats retained {len(a['duplicates_retained'])}. Source: {c['file']}. Descriptive only."
    (d/'caption.txt').write_text(cap,encoding='utf8')
    result=dict(case_id=c['case_id'],plan=c,source=a,rows=rows,marks=marks,series=groups,limits=bounds,svg_sha256=digest(svg))
    (d/'audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    return result
if __name__=='__main__':render(Path(sys.argv[1]),Path(sys.argv[2]))
