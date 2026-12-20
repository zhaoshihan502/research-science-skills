"""PaperTalk 1.0. Paths in plans are relative to the working directory."""
import sys,json,re,shutil,tempfile,subprocess,hashlib,unicodedata
from pathlib import Path
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(errors='backslashreplace')
import pptx
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.text import MSO_AUTO_SIZE
from PIL import Image
try: import pymupdf as pdf
except ImportError: import fitz as pdf

def write(path,obj):
    Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def norm(s):return ''.join(unicodedata.normalize('NFKC',s).split())
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inventory(path):
    d=Presentation(path)
    def shapes(s):
        for i,x in enumerate(s.shapes):
            print(i,x.name,'ph',x.placeholder_format.idx if x.is_placeholder else '-',*[round((v or 0)/12700) for v in (x.left,x.top,x.width,x.height)],getattr(x,'text','')[:80])
    for mi,m in enumerate(d.slide_masters):
        for i,l in enumerate(m.slide_layouts):
            print('master',mi,'layout',i,l.name);shapes(l)
    for i,s in enumerate(d.slides):print('slide',i+1,s.slide_layout.name);shapes(s)

def extract(path,folder):
    o=Path(folder);o.mkdir(exist_ok=True,parents=True)
    with pdf.open(path) as doc:
        if doc.needs_pass:raise ValueError('encrypted PDF')
        for n,page in enumerate(doc,1):
            (o/f'p{n}.txt').write_text(page.get_text(sort=True),encoding='utf8')
            page.get_pixmap(matrix=pdf.Matrix(1,1)).save(str(o/f'p{n}.png'))
            write(o/f'p{n}.json',[list(b[:5]) for b in page.get_text('blocks') if b[6]==0])
def crop(src,n,coords,target):
    with pdf.open(src) as doc:
        page=doc[int(n)-1];box=pdf.Rect(*map(float,coords.split(',')))
        if box.is_empty or not page.rect.contains(box):raise ValueError('invalid crop')
        page.get_pixmap(clip=box,matrix=pdf.Matrix(3,3)).save(target)

def replace(x,text,pt=None):
    tf=x.text_frame
    tf.word_wrap=True;tf.auto_size=MSO_AUTO_SIZE.NONE
    lines=text.split('\n')
    for i,line in enumerate(lines):
        p=tf.paragraphs[i] if i<len(tf.paragraphs) else tf.add_paragraph()
        if p.runs:
            p.runs[0].text=line
            for r in p.runs[1:]:r.text=''
        else:p.text=line
        if pt:
            for r in p.runs:r.font.size=Pt(pt)
    for p in tf.paragraphs[len(lines):]:p.clear()

def build(plan,folder):
    c=read(plan);o=Path(folder);o.mkdir(exist_ok=True,parents=True)
    src=c['base'];d=Presentation(src);pages=c['pages'];issues=[];ledger=[]
    if c['mode']=='new':
        ids=d.slides._sldIdLst
        for item in list(ids):d.part.drop_rel(item.rId);ids.remove(item)
    elif c['mode']!='edit' or len(d.slides)!=len(pages):raise ValueError('check edit count')
    if len(pages)!=c['count']:issues.append('page count')
    if sum(p['seconds'] for p in pages)>c['seconds']:issues.append('over time')
    for n,p in enumerate(pages,1):
        def warn(msg):issues.append([n,msg])
        if not p['evidence'] or not p['claim'].strip():warn('missing evidence or claim')
        if (c['mode']=='new' or p.get('edit_notes')) and (not p['notes'].strip() or norm(p['notes'])==norm(p['claim'])):warn('notes')
        for e in p['evidence']:
            f=Path(e['source'])
            if not f.is_file() or not e['locator'].strip():warn('source missing');continue
            e['sha256']=digest(f)
            if f.suffix.lower()=='.pdf':
                with pdf.open(f) as doc:
                    if not 1<=e['page']<=len(doc):warn('source page');continue
                    text=doc[e['page']-1].get_text()
            elif f.suffix.lower() in ('.txt','.md','.csv'):text=f.read_text(encoding='utf8')
            else:text=''
            e['quote_hit']=bool(norm(e['quote'])) and norm(e['quote']) in norm(text)
            if not e['quote_hit']:warn('inspect quote or image manually: '+e['locator'])
        s=d.slides[n-1] if c['mode']=='edit' else d.slides.add_slide(d.slide_masters[p.get('master',0)].slide_layouts[p['layout']])
        original=list(s.shapes)
        for b in p['blocks']:
            if 'shape' in b:x=original[b['shape']]
            elif 'ph' in b:x=s.placeholders[b['ph']]
            else:x=None
            rect=[Pt(v) for v in b['box']] if 'box' in b else [x.left,x.top,x.width,x.height]
            l,t,w,h=rect
            if min(l,t)<0 or min(w,h)<=0 or l+w>d.slide_width+10 or t+h>d.slide_height+10:warn('bounds')
            if 'image' in b or 'table' in b or 'chart' in b:
                if x is not None:
                    if not x.is_placeholder or getattr(x,'text','').strip():raise ValueError('protect existing shape')
                    x._element.getparent().remove(x._element)
                if 'chart' in b:
                    from revise import add_chart
                    add_chart(s,b,rect)
                elif 'image' in b:
                    with Image.open(b['image']) as im:a,z=im.size
                    k=min(w/a,h/z);ww,hh=int(a*k),int(z*k)
                    s.shapes.add_picture(b['image'],int(l+(w-ww)/2),int(t+(h-hh)/2),ww,hh)
                else:
                    rows=b['table'];tab=s.shapes.add_table(len(rows),len(rows[0]),*rect).table
                    for i,row in enumerate(rows):
                        if len(row)!=len(rows[0]):raise ValueError('ragged table')
                        for j,val in enumerate(row):replace(tab.cell(i,j),str(val),b.get('pt',16))
            else:
                if x is None:x=s.shapes.add_textbox(*rect)
                elif 'box' in b:x.left,x.top,x.width,x.height=rect
                replace(x,b['text'],b.get('pt'))
        if c['mode']=='new' or p.get('edit_notes'):
            s.notes_slide.notes_text_frame.text=p['notes']
        ledger.append(dict(p,slide=n,layout_used=s.slide_layout.name))
    dest=o/c.get('filename','presentation.pptx')
    if dest.resolve()==Path(src).resolve():raise ValueError('protect baseline')
    d.save(str(dest))
    saved=Presentation(str(dest))
    for n,s in enumerate(saved.slides,1):
        if (c['mode']=='new' or pages[n-1].get('edit_notes')) and pages[n-1]['notes'] not in s.notes_slide.notes_text_frame.text:issues.append([n,'notes lost'])
    write(o/'evidence.json',ledger)
    from guard import run
    issues.extend(run(plan,folder))
    write(o/'version.json',dict(base=digest(src),deck=digest(dest),python_pptx=pptx.__version__,changes=c['changes'],issues=issues))
    result=dict(case_id=c['case_id'],status='partial',sources='evidence.json',uncertainty=issues+['verify render and original contract'],changes=c['changes'],presentation=dest.name)
    write(o/'result.json',result);print(issues)

def render(path):
    f=Path(path).resolve();exe=shutil.which('libreoffice') or shutil.which('soffice')
    if not exe:raise RuntimeError('No LibreOffice. Render with authorized PowerPoint or report partial.')
    with tempfile.TemporaryDirectory() as td:
        t=Path(td)
        subprocess.run([exe,'-env:UserInstallation='+(t/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',td,str(f)],timeout=110,check=True)
        shutil.copyfile(t/(f.stem+'.pdf'),f.with_suffix('.pdf'))
    verify(str(f))
def verify(path):
    f=Path(path);d=Presentation(path);log=[]
    with pdf.open(f.with_suffix('.pdf')) as doc:
        if len(doc)!=len(d.slides):raise ValueError('render count')
        for i,page in enumerate(doc):
            txt=norm(page.get_text())
            for x in d.slides[i].shapes:
                parts=[getattr(x,'text','')]
                if x.has_table:parts.extend(c.text for c in x.table.iter_cells())
                for v in parts:
                    if norm(v) and norm(v) not in txt:log.append([i+1,v,'check rendered text'])
            page.get_pixmap(matrix=pdf.Matrix(1.5,1.5)).save(str(f.parent/f'slide-{i+1}.png'))
    write(f.parent/'render-check.json',dict(pdf=digest(f.with_suffix('.pdf')),pages=len(d.slides),review=log))
    print(log)
if __name__=='__main__':
    dict(inventory=inventory,extract=extract,crop=crop,build=build,render=render,verify=verify)[sys.argv[1]](*sys.argv[2:])