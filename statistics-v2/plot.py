"""Optional SVG diagnostic made from included observations only."""
from xml.etree import ElementTree as E
import math

def plot(row,c,target):
    j=row['plan'];cols=j['columns'];mode=j['mode']
    pts=[r for r in row['records'] if r['status']=='included']
    labels=list(row['summary'])
    if mode=='linear':
        x=[v['values'][1] for v in pts];y=[v['values'][0] for v in pts];xk,yk=cols[1],cols[0]
    elif len(cols)==2:
        x=[v['values'][0] for v in pts];y=[v['values'][1] for v in pts];xk,yk=cols
    else:
        x=[labels.index(v['group']) for v in pts];y=[v['values'][0] for v in pts];yk=cols[0];xk=None
    W=max(780,150*len(labels)+180); H=480
    root=E.Element('svg',xmlns='http://www.w3.org/2000/svg',width=str(W),height=str(H),viewBox=f'0 0 {W} {H}')
    def el(k,**attrs):return E.SubElement(root,k,{n.replace('_','-'):str(v) for n,v in attrs.items()})
    def label(a,b,t,size=14,anchor='middle'):
        node=el('text',x=a,y=b,font_size=size,font_family='sans-serif',text_anchor=anchor,fill='#17334a');node.text=t
    def scale(v,lo,hi):
        m=min(v);d=max(v)-m
        return lambda a:lo+(hi-lo)*((a-m)/d if d else .5)
    def unit(k):return k+' ('+c['units'][k]+')'
    X=scale(x,145,W-100);Y=scale(y,372,95)
    el('rect',width=W,height=H,fill='white')
    label(24,30,unit(yk)+'   ·   n='+str(len(y)),18,'start')
    label(24,56,'Raw observations · unadjusted' if xk else 'Horizontal jitter only · orange marks show medians',13,'start')
    for tick in sorted(set(min(y)+(max(y)-min(y))*i/4 for i in range(5))):
        el('line',x1=100,x2=W-45,y1=Y(tick),y2=Y(tick),stroke='#dae2e8')
        label(90,Y(tick)+5,f'{tick:.5g}',13,'end')
    for a,b,r in zip(x,y,pts):
        jitter=0 if xk else 38*((r['record']*.61803399)%1-.5)
        dot=el('circle',cx=X(a)+jitter,cy=Y(b),r=3,fill='#006784',fill_opacity=.48)
        E.SubElement(dot,'title').text=f"record {r['record']} | {a if xk else labels[a]}, {b}"
    if xk:
        for v in sorted(set(min(x)+(max(x)-min(x))*i/4 for i in range(5))):label(X(v),407,f'{v:.5g}')
        label(W/2,450,unit(xk))
    else:
        for i,key in enumerate(labels):
            info=row['summary'][key][yk];y0=Y(info['median'])
            el('line',x1=X(i)-27,x2=X(i)+27,y1=y0,y2=y0,stroke='#ba4b0b',stroke_width=3)
            label(X(i),408,key);label(X(i),430,'n='+str(info['n']))
        label(W/2,462,j.get('group',''))
    E.ElementTree(root).write(target,encoding='utf-8',xml_declaration=True)