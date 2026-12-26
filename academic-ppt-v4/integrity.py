"""Compare serialized chart, embedded sheet and authorized edit scope."""
from deck import *
from revise import compare
from decimal import Decimal
from lxml import etree as ET
from zipfile import ZipFile
import csv,io

def cells(chart):
    blob=chart.part.chart_workbook.xlsx_part.blob
    with ZipFile(io.BytesIO(blob)) as z:
        def xml(k):return ET.fromstring(z.read(k))
        strings=[''.join(t.itertext()) for t in xml('xl/sharedStrings.xml').findall('{*}si')] if 'xl/sharedStrings.xml' in z.namelist() else []
        result={}
        for c in xml('xl/worksheets/sheet1.xml').iterfind('.//{*}c'):
            v=c.findtext('{*}v')
            if v is not None:result[c.get('r')]=strings[int(v)] if c.get('t')=='s' else v
        return result

def verify_chart(ch,b):
    with open(b['csv'],encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
    cats=[r[b['category']] for r in rows]
    if list(x.label for x in ch.plots[0].categories)!=cats:yield 'categories'
    if [s.name for s in ch.series]!=b['series']:yield 'series names'
    axis=ch.value_axis
    if not axis.has_title or norm(axis.axis_title.text_frame.text)!=norm(b['unit']):yield 'axis unit'
    if axis.tick_labels.number_format!=b['format']:yield 'number format'
    sheet=cells(ch)
    if [sheet.get('A'+str(i+2)) for i in range(len(rows))]!=cats:yield 'sheet categories'
    for i,(name,s) in enumerate(zip(b['series'],ch.series)):
        values=[Decimal(r[name]) for r in rows]
        if [Decimal(str(v)) for v in s.values]!=values:yield 'chart values '+name
        if i>=25:yield 'inspect wide sheet';continue
        col=chr(66+i)
        if sheet.get(col+'1')!=name or [Decimal(sheet[col+str(j+2)]) for j in range(len(rows))]!=values:yield 'sheet '+name

def inspect(c,f,o):
    d=Presentation(str(f));flags=[]
    for n,(s,p) in enumerate(zip(d.slides,c['pages']),1):
        specs=p.get('chart_sources',[b for b in p['blocks'] if 'chart' in b])
        charts=[x.chart for x in s.shapes if x.has_chart]
        if len(charts)!=len(specs):flags.append([n,'chart count or binding missing'])
        for ch,b in zip(charts,specs):
            try:
                for msg in verify_chart(ch,b):flags.append([n,msg])
            except Exception as e:flags.append([n,'chart review',str(e)])
        if s.shapes.title is not None and norm(s.shapes.title.text)!=norm(p.get('expected_title',p['claim'])):
            flags.append([n,'title mismatch'])
        if not s.has_notes_slide or not s.notes_slide.notes_text_frame or not s.notes_slide.notes_text_frame.text.split('[Sources]')[0].strip():
            flags.append([n,'missing notes'])
    if c['mode']=='edit':
        changes=compare(c['base'],str(f),o/'changes.json')
        for row,p in zip(changes,c['pages']):
            n=row['page']
            if row['notes_changed'] and not p.get('edit_notes'):flags.append([n,'protected notes'])
            if row['layouts'][0]!=row['layouts'][1]:flags.append([n,'layout changed'])
            actual={x['id'] for x in row['objects']}
            allowed=set(map(str,p.get('allowed_ids',[])))
            if actual!=allowed:flags.append([n,'scope mismatch',sorted(actual),sorted(allowed)])
    write(o/'integrity.json',dict(deck=digest(f),flags=flags))
    return flags