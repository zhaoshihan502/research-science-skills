"""Bind role slots, audit the saved deck against the actual template."""
from deck import *
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree
from itertools import combinations
from math import ceil
from zipfile import ZipFile

def rect(x):
    vals=(x.left,x.top,x.width,x.height)
    if None not in vals:return [round(v/12700,2) for v in vals]

def kind(x):
    return x.placeholder_format.type.name if x.is_placeholder else 'FREE'

def slots(layout):
    return {x.placeholder_format.idx:x for x in layout.placeholders if kind(x) not in ('FOOTER','DATE','SLIDE_NUMBER','HEADER')}

def resolve(plan,target):
    c=read(plan);d=Presentation(c['base'])
    for i,p in enumerate(c['pages'],1):
        if c['mode']!='new':continue
        options=[]
        for mi,m in enumerate(d.slide_masters):
            if mi!=p.get('master',mi):continue
            for li,l in enumerate(m.slide_layouts):
                if li!=p.get('layout',li):continue
                avail=slots(l);assigned=[];score=0
                for b in p['blocks']:
                    if 'box' in b and 'ph' not in b and 'slot' not in b:continue
                    types={'title':['TITLE','CENTER_TITLE'],'subtitle':['SUBTITLE','BODY','OBJECT'],
                           'body':['BODY','OBJECT'],'image':['PICTURE','OBJECT','BODY'],
                           'table':['TABLE','OBJECT','BODY'],'chart':['CHART','OBJECT','BODY']}[b.get('slot','body')]
                    candidates=[(types.index(kind(x)),x.left or 0,j) for j,x in avail.items() if kind(x) in types and rect(x)]
                    if 'ph' in b:
                        key=b['ph']
                        if key not in avail:break
                    elif candidates:
                        cost,_,key=min(candidates);score+=cost
                    else:break
                    assigned.append((b,key));del avail[key]
                else:
                    for b,key in assigned:
                        x=slots(l)[key]
                        if b.get("slot")=="title" and p.get("role") not in ("cover","section"):
                            if (x.top or 0)>d.slide_height*.26:score+=10
                            if kind(x)=="CENTER_TITLE":score+=5
                            if any(t in l.name.lower() for t in ("section","vertical","divider")):score+=6
                        if b.get("slot")=="body" and rect(x) and x.height<d.slide_height*.35:score+=4
                    options.append((score+len(avail)*2,mi,li,assigned))
        if not options:raise ValueError(f'page {i}: inspect inventory; pin layout or supply safe box')
        _,p['master'],p['layout'],pairs=min(options,key=lambda v:v[:3])
        for b,key in pairs:b['ph']=key
    write(target,c)

def fingerprint(part):
    root=etree.fromstring(part.blob)
    return hashlib.sha256(etree.tostring(root,method='c14n')).hexdigest()

def theme(master):return master.part.part_related_by(RT.THEME)
def fonts(m):
    root=etree.fromstring(theme(m).blob)
    return {k:[x.get('typeface') for x in root.xpath('//*[local-name()=$k]/*[local-name()="latin" or local-name()="ea" or @script="Hans"]',k=k)] for k in ('majorFont','minorFont')}

def audit(plan,deck,out):
    c=read(plan);base=Presentation(c.get('template',c['base']));d=Presentation(deck)
    issues=[];pages=[];seen={}
    if (base.slide_width,base.slide_height)!=(d.slide_width,d.slide_height):issues.append('canvas mismatch')
    if len(d.slides)!=len(c['pages']):issues.append('page count')
    with ZipFile(deck) as z:
        if z.testzip():issues.append('package CRC')
    for i,s in enumerate(d.slides,1):
        if i>len(c['pages']):break
        p=c['pages'][i-1];l=s.slide_layout;m=l.slide_master
        ref=base.slide_masters[p.get('master',0)];layout=ref.slide_layouts[p['layout']]
        flags=[];items=[];expected=slots(layout)
        for tag,a,b in [('layout',l.part,layout.part),('master',m.part,ref.part),('theme',theme(m),theme(ref))]:
            if fingerprint(a)!=fingerprint(b):flags.append(tag+' differs')
        for x in s.shapes:
            r=rect(x);k=kind(x);idx=x.placeholder_format.idx if x.is_placeholder else None
            if not r:flags.append([x.name,'geometry unavailable']);continue
            a,b,w,h=r
            if min(a,b)<-.1 or a+w>d.slide_width/12700+.1 or b+h>d.slide_height/12700+.1:flags.append([x.name,'outside canvas'])
            delta=None
            if idx in expected and rect(expected[idx]):
                delta=[round(u-v,2) for u,v in zip(r,rect(expected[idx]))]
                if max(map(abs,delta))>c.get('tolerance_pt',1):flags.append([x.name,'slot drift',delta])
            txt=getattr(x,'text','')
            if not txt.strip() and x.is_placeholder and x.has_text_frame:continue
            if txt:
                sizes=[run.font.size.pt for para in x.text_frame.paragraphs for run in para.runs if run.font.size]
                pt=max(sizes or [c.get('title_pt',28) if k in ('TITLE','CENTER_TITLE') else c.get('body_pt',18)])
                if sizes and min(sizes)<c.get('min_pt',12):flags.append([x.name,'small text'])
                lines=sum(max(1,ceil(sum(1 if unicodedata.east_asian_width(ch) in 'WF' else .53 for ch in line)*pt/max(1,w-14))) for line in txt.splitlines())
                if lines*pt*1.12>h:flags.append([x.name,'possible overflow',lines])
            items.append(dict(id=x.shape_id,name=x.name,kind=k,ph=idx,box=r,delta_pt=delta))
        for block in p['blocks']:
            if 'ph' in block and 'text' in block and not any(x['ph']==block['ph'] for x in items):flags.append(['missing text slot',block['ph']])
        for x,y in combinations(items,2):
            a,b,w,h=x['box'];e,f,u,v=y['box']
            if min(a+w,e+u)-max(a,e)>2 and min(b+h,f+v)-max(b,f)>2:flags.append(['review overlap',x['name'],y['name']])
        from quality import inspect_slide
        inspect_slide(s,p,c,expected,flags,seen)
        pages.append(dict(page=i,layout=l.name,master_part=str(m.part.partname),layout_part=str(l.part.partname),theme_part=str(theme(m).partname),theme_fonts=fonts(m),objects=items,review=flags))
    write(out,dict(template=digest(c.get('template',c['base'])),deck=digest(deck),issues=issues,pages=pages))
    print(issues,[(p['page'],p['review']) for p in pages if p['review']])
if __name__=='__main__':dict(resolve=resolve,audit=audit)[sys.argv[1]](*sys.argv[2:])