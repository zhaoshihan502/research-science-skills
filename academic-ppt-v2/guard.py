"""Independent checks on saved slides. Findings are review requests, not grades."""
from deck import *
from decimal import Decimal
from template import audit

def clean(v):
    return unicodedata.normalize('NFKC',v).replace('−','-').replace('μ','µ')
REF=re.compile(r'(?i)(?<![a-z])(?P<type>fig(?:ure)?s?\.?|tables?|图|表)\s*(?P<num>S?\d+[a-z]?)(?![a-z\d])')
def refs(v):
    return {('table' if m['type'].lower().startswith(('t','表')) else 'fig')+m['num'].lower() for m in REF.finditer(clean(v))}
QUANT=re.compile(r'(?<![\w.])([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[Ee][+-]?\d+)?)\s*(%|分钟|小时|秒|毫秒|min|ms|kg|mg|µg|g|µL|mL|L|mm|cm|km|µm|m|°C|Hz|kHz|h|s|mM|µM|nM|M)?(?![a-zA-Z0-9])')
def quantities(v):
    s=REF.sub(' ',clean(v))
    s=re.sub(r'(?<=[\u3400-\u9fff])(?=[+−\d.-])',' ',s)
    s=re.sub(r'(?<=\d),(?=\d{3}\b)','',s)
    return [(Decimal(m[1]),m[2] or '') for m in QUANT.finditer(s)]
def duration(s,c):
    han=len(re.findall(r'[\u3400-\u9fff]',s))
    words=len(re.findall(r'[a-zA-Z0-9µα-ω]+(?:[.\'-][a-zA-Z0-9]+)*',s))
    return round(60*(han/c.get('cpm',220)+words/c.get('wpm',125))+c.get('pause',2),1)
def page_text(shapes):
    for x in shapes:
        if hasattr(x,'shapes'):yield from page_text(x.shapes)
        if x.has_text_frame:yield x.text
        if x.has_table:
            for row in x.table.rows:yield ' '.join(c.text for c in row.cells)
        if x.has_chart:
            for s in x.chart.series:yield str(s.name)
def source(e):
    p=Path(e['source'])
    if p.suffix.lower()=='.pdf':
        with pdf.open(p) as book:
            if not 1<=e['page']<=len(book):raise ValueError('page')
            return book[e['page']-1].get_text()
    if p.suffix.lower() in ['.txt','.md','.csv']:return p.read_text(encoding='utf-8-sig')
    return ''

def run(plan,folder):
    c=read(plan);o=Path(folder);f=o/c.get('filename','presentation.pptx')
    d=Presentation(str(f));rows=[];total=0;findings=[]
    audit(plan,str(f),o/'geometry.json');g=read(o/'geometry.json')
    from integrity import inspect
    findings.extend(inspect(c,f,o))
    findings.extend(g['issues'])
    for n,(p,s) in enumerate(zip(c['pages'],d.slides),1):
        errs=list(g['pages'][n-1]['review'])
        evidence=[];allowed=set();values=[];quotes=[]
        for e in p['evidence']:
            try:txt=source(e)
            except Exception as ex:errs.append(['source',str(ex)]);continue
            loc=refs(e['locator']);q=e['quote']
            hit=bool(norm(q)) and norm(q) in norm(txt)
            if not hit:errs.append(['quote',e['locator']])
            if not loc.issubset(refs(txt)):errs.append(['locator',e['locator']])
            if hit:
                quotes.append(q);values+=quantities(q);allowed|=loc&refs(txt)
            evidence.append(dict(e,sha256=digest(e['source']),literal_hit=hit))
        surface='\n'.join(page_text(s.shapes))
        notes=(s.notes_slide.notes_text_frame.text if s.has_notes_slide and s.notes_slide.notes_text_frame else '').split('\n[Sources]')[0]
        if not notes.strip() or norm(notes)==norm(surface):errs.append(['notes','missing or duplicate'])
        if norm(p['claim']) not in norm(surface):errs.append(['claim','not verbatim on slide'])
        for label,text in [('slide',surface),('notes',notes)]:
            for r in sorted(refs(text)-allowed):errs.append(['citation',label,r])
            for v,u in quantities(text):
                if (v,u) not in values:errs.append(['quantity',label,str(v),u])
        for pair in p.get('bindings',[]):
            if not any(norm(pair['source']) in norm(q) for q in quotes) or norm(pair['display']) not in norm(surface):
                errs.append(['binding',pair])
        if re.search('nonrandom|not random|observational|非随机|观察性', ' '.join(quotes),re.I) and re.search(r'caused|causes|proved|导致|证实因果',surface,re.I):
            errs.append(['causality','check study design'])
        secs=duration(notes,c);total+=secs
        if secs>p['seconds']:errs.append(['timing',secs,p['seconds']])
        if errs:findings.append([n,errs])
        rows.append(dict(slide=n,role=p.get('role'),claim=p['claim'],sources=evidence,estimated_seconds=secs,
                         allocated_seconds=p['seconds'],review=errs))
    if total>c['seconds']:findings.append(['total duration',total])
    write(o/'review.json',dict(deck=digest(f),pages=rows,estimated_seconds=total,flags=findings))
    return findings
if __name__=='__main__':print(run(*sys.argv[1:]))
