"""Guarded native edits, slide lineage and CSV-backed charts."""
from deck import *
from zipfile import ZipFile
from lxml import etree as ET
import csv,math
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE
from decimal import Decimal

def chart_data(b):
    with open(b['csv'],encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    cats=[r[b['category']] for r in rows]
    if not cats or len(set(cats))!=len(cats) or not all(cats):raise ValueError('ambiguous categories')
    data=CategoryChartData();data.categories=cats
    for col in b['series']:
        values=[Decimal(r[col]) for r in rows]
        if not all(v.is_finite() and Decimal(str(float(v)))==v for v in values):raise ValueError('numeric precision')
        data.add_series(col,[float(v) for v in values],number_format=b['format'])
    return data

def add_chart(slide,b,rect):
    kind={'bar':XL_CHART_TYPE.BAR_CLUSTERED,'column':XL_CHART_TYPE.COLUMN_CLUSTERED,'line':XL_CHART_TYPE.LINE_MARKERS}[b['chart']]
    chart=slide.shapes.add_chart(kind,*rect,chart_data(b)).chart
    chart.has_legend=len(b['series'])>1
    chart.value_axis.has_title=True
    chart.value_axis.axis_title.text_frame.text=b['unit']
    if b['chart']!='line' and all(v>=0 for s in chart.series for v in s.values):chart.value_axis.minimum_scale=0
    chart.value_axis.tick_labels.number_format=b['format']
    b['csv_sha256']=digest(b['csv'])

def snapshot(d):
    def walk(shapes):
        for x in shapes:
            row=dict(name=x.name,bounds=[x.left,x.top,x.width,x.height],text=getattr(x,'text',''),
                     xml=hashlib.sha256(x._element.xml.encode()).hexdigest())
            if x.has_chart:
                row['series']=[[s.name,list(s.values)] for s in x.chart.series]
                row['categories']=[c.label for c in x.chart.plots[0].categories]
            if x.has_table:row['cells']=[c.text for c in x.table.iter_cells()]
            if x.shape_type==MSO_SHAPE_TYPE.PICTURE:row['image']=hashlib.sha256(x.image.blob).hexdigest()
            yield str(x.shape_id),row
            if x.shape_type==MSO_SHAPE_TYPE.GROUP:yield from walk(x.shapes)
    return [dict(layout=s.slide_layout.name,objects=dict(walk(s.shapes)),
             notes=s.notes_slide.notes_text_frame.text if s.has_notes_slide and s.notes_slide.notes_text_frame is not None else '') for s in d.slides]

def compare(before,after,out):
    a,b=[snapshot(Presentation(x)) for x in (before,after)]
    rows=[]
    for i in range(max(len(a),len(b))):
        x=a[i] if i<len(a) else {};y=b[i] if i<len(b) else {}
        left=x.get('objects',{});right=y.get('objects',{})
        edits=[dict(id=k,old=left.get(k),new=right.get(k)) for k in sorted(left.keys()|right.keys()) if left.get(k)!=right.get(k)]
        rows.append(dict(page=i+1,changed=x!=y,objects=edits,notes_changed=x.get('notes')!=y.get('notes'),layouts=[x.get('layout'),y.get('layout')]))
    write(out,dict(before=digest(before),after=digest(after),pages=rows))
    return rows

def patch(src,plan,dst):
    if Path(dst).exists():raise FileExistsError('choose a new version')
    job=read(plan);doc=Presentation(src);parts={};log=[]
    if digest(src)!=job['sha256']:raise ValueError('stale base')
    with ZipFile(src) as z:
        for op in job['edits']:
            n=op['page']
            if not 1<=n<=len(doc.slides):raise IndexError(n)
            slide=doc.slides[n-1]
            part=str(slide.part.partname).lstrip('/')
            root=parts.setdefault(part,ET.fromstring(z.read(part)))
            ns=root.nsmap
            shapes=root.xpath('.//p:sp[p:nvSpPr/p:cNvPr/@id=$id]',namespaces=ns,id=str(op['id']))
            if len(shapes)!=1:raise ValueError('not one editable text shape')
            old=op['old'];new=op['new']
            if not old or old==new or any(c in old+new for c in '\r\n\v'):raise ValueError('invalid edit')
            matches=[]
            for para in shapes[0].xpath('./p:txBody/a:p',namespaces=ns):
                group=[]
                for node in list(para)+[None]:
                    if node is not None and node.tag=='{'+ns['a']+'}r' and node.find('{'+ns['a']+'}t') is not None:
                        group.append(node.find('{'+ns['a']+'}t'));continue
                    text=''.join(x.text or '' for x in group)
                    pos=text.find(old)
                    while pos>=0:
                        matches.append((pos,group));pos=text.find(old,pos+1)
                    group=[]
            if len(matches)!=1:raise ValueError('missing or ambiguous match')
            start,nodes=matches[0];end=start+len(old);pos=0;pieces=[]
            for x in nodes:
                t=x.text or ''
                if pos<end and pos+len(t)>start and t:pieces.append((x,max(start-pos,0),min(end-pos,len(t))))
                pos+=len(t)
            def style(x):
                props=x.getparent().find('{'+ns['a']+'}rPr')
                return ET.tostring(props,method='c14n',exclusive=True) if props is not None else b''
            if len({style(x) for x,_,_ in pieces})!=1:raise ValueError('mixed run styling')
            for j,(x,a,b) in enumerate(pieces):
                x.text=x.text[:a]+(new if j==0 else '')+x.text[b:]
            log.append(dict(op,part=part))
        with ZipFile(dst,'x') as out:
            for info in z.infolist():
                name=info.filename
                out.writestr(info,ET.tostring(parts[name],encoding='UTF-8',xml_declaration=True,standalone=True) if name in parts else z.read(name))
    with ZipFile(src) as a,ZipFile(dst) as b:
        untouched=all(a.read(k)==b.read(k) for k in a.namelist() if k not in parts)
    pages=compare(src,dst,dst+'.diff.json')
    expected={(x['page'],str(x['id'])) for x in log}
    actual={(p['page'],x['id']) for p in pages for x in p['objects']}
    write(dst+'.log.json',dict(operations=log,untouched_parts_identical=untouched,scope_ok=expected==actual))
    if not untouched or expected!=actual:raise ValueError('scope mismatch; revert to source')
if __name__=='__main__':
    if sys.argv[1]=='list':print(json.dumps(snapshot(Presentation(sys.argv[2])),ensure_ascii=False,indent=2))
    else:dict(patch=patch,diff=compare)[sys.argv[1]](*sys.argv[2:])