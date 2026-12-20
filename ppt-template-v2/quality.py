"""Inspect final objects, not only their placeholders."""
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.dml import MSO_COLOR_TYPE
from pptx.util import Pt
from hashlib import sha256
from pathlib import Path
from decimal import Decimal
import csv

def lum(rgb):
    def lin(v):
        x=v/255
        return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
    return sum(w*lin(v) for w,v in zip((.2126,.7152,.0722),rgb))

def chartcheck(ch,b):
    with open(b['csv'],encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    if [x.label for x in ch.plots[0].categories]!=[r[b['category']] for r in rows]:yield 'categories'
    if [s.name for s in ch.series]!=b['series']:yield 'series'
    for col,s in zip(b['series'],ch.series):
        if [Decimal(str(v)) for v in s.values]!=[Decimal(r[col]) for r in rows]:yield 'chart values'
    if not ch.value_axis.has_title or ch.value_axis.axis_title.text_frame.text!=b['unit']:yield 'unit'

def inspect_slide(s,p,c,slots,flags,seen):
    from template import rect
    footer=p.get('required_footer',c.get('required_footer'))
    if footer and not any(footer in getattr(x,'text','') for parent in (s,s.slide_layout,s.slide_layout.slide_master) for x in parent.shapes):
        flags.append(['missing footer',footer])
    title=s.shapes.title
    if title is not None:
        if title.text.strip()!=p.get('expected_title',p['claim']).strip():flags.append(['title vs claim',title.text])
        key=(p.get('master',0),p['layout'],p.get('style_group','default'))
        for line in title.text_frame.paragraphs:
            for run in line.runs:
                if not run.text.strip():continue
                size=run.font.size.pt if run.font.size else None
                face=run.font.name
                if size is not None and size<c.get('min_title_pt',20):flags.append(['title size',size])
                if size and size!=seen.setdefault((key,'size'),size):flags.append(['title size drift',size])
                if face and face!=seen.setdefault((key,'face'),face):flags.append(['title font drift',face])
                color=run.font.color
                if color.type==MSO_COLOR_TYPE.RGB:
                    rgb=color.rgb;bg=bytes.fromhex(p.get('background_hex',c.get('background_hex','FFFFFF')).lstrip('#'))
                    a,b=sorted([lum(rgb),lum(bg)])
                    ratio=(b+.05)/(a+.05)
                    if ratio<3:flags.append(['verify contrast',str(rgb),round(ratio,2)])
    for kind,objects in [('image',[x for x in s.shapes if x.shape_type==MSO_SHAPE_TYPE.PICTURE]),
                         ('chart',[x for x in s.shapes if x.has_chart]),('table',[x for x in s.shapes if x.has_table])]:
        blocks=[b for b in p.get('media',p['blocks']) if kind in b]
        for i,b in enumerate(blocks):
            try:
                x=next(t for t in objects if t.shape_id==b['id']) if 'id' in b else objects[i]
                area=b['box'] if 'box' in b else rect(slots[b['ph']])
                l,t,w,h=area
                if kind=='image':
                    iw,ih=x.image.size
                    if any(abs(v)>.0001 for v in (x.crop_left,x.crop_right,x.crop_top,x.crop_bottom)):flags.append(['crop',x.name])
                    if abs(x.width*ih/(x.height*iw)-1)>.01:flags.append(['stretch',x.name])
                    if sha256(x.image.blob).digest()!=sha256(Path(b['image']).read_bytes()).digest():flags.append(['check image source',x.name])
                    k=min(w/iw,h/ih);area=[l+(w-iw*k)/2,t+(h-ih*k)/2,iw*k,ih*k]
                if max(abs(a-v) for a,v in zip(rect(x),area))>c.get('tolerance_pt',1):flags.append(['media drift',x.name])
                if kind=='chart':flags.extend([[msg,x.name] for msg in chartcheck(x.chart,b)])
                if kind=='table':
                    if [[v.text for v in r.cells] for r in x.table.rows]!=[list(map(str,r)) for r in b['table']]:flags.append(['table cells',x.name])
            except Exception as ex:flags.append(['review media',kind,i,type(ex).__name__])
