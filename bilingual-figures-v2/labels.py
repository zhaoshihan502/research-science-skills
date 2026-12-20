"""Apply one requested language variant to an immutable source."""
from pathlib import Path
import sys,json,hashlib,csv
from xml.etree import ElementTree as ET
from PIL import Image,ImageDraw,ImageChops
from typeset import require,layout,paint

NS='http://www.w3.org/2000/svg'
ET.register_namespace('',NS)
ET.register_namespace('xlink','http://www.w3.org/1999/xlink')
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def render(root):
    import pymupdf
    with pymupdf.open(stream=ET.tostring(root,encoding='utf-8'),filetype='svg') as doc:
        px=doc[0].get_pixmap(alpha=False)
        return Image.frombytes('RGB',(px.width,px.height),px.samples).convert('RGBA')
def overlap(a,b,gap=0):
    return all(a[i]<b[i+2]+gap and b[i]<a[i+2]+gap for i in [0,1])
def valid(b,w,h):
    require(len(b)==4 and all(type(k)==int for k in b) and 0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h,'invalid box '+str(b))
def mask(size,boxes):
    m=Image.new('L',size)
    for x,y,r,b in boxes:ImageDraw.Draw(m).rectangle([x,y,r-1,b-1],fill=255)
    return m
def outside(a,b,m):
    require(a.size==b.size,'size mismatch')
    for ch in ImageChops.difference(a,b).split():
        require(not ImageChops.multiply(ch,ImageChops.invert(m)).getbbox(),'changed protected pixels')

def assign(jobs,langs,protected):
    choices={j['id']:layout(j,langs) for j in jobs}
    order=sorted(choices,key=lambda k:len(choices[k]))
    picked={};steps=0
    def visit(i):
        nonlocal steps
        if i==len(order):return True
        k=order[i]
        for box,lines in choices[k]:
            steps+=1;require(steps<=20000,'partition layout into smaller regions')
            if any(overlap(box,b,2) for b in protected+[v[0] for v in picked.values()]):continue
            picked[k]=(box,lines)
            if visit(i+1):return True
            del picked[k]
        return False
    require(visit(0),'no collision-free placement')
    return picked

def run(plan,d):
    c=read(plan);base=plan.parent;source=base/c['source'];raw=source.read_bytes()
    require(sha(raw)==c['sha256'],'wrong original')
    langs=c['languages']
    require(langs in [['zh'],['en'],['zh','en'],['en','zh']],'explicit language variant required')
    jobs=c['labels'];ids=[j['id'] for j in jobs]
    require(c['case_id'] and ids and len(set(ids))==len(ids)==c['count'],'check target inventory')
    if 'table' in c:
        table={}
        with (base/c['table']).open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                require(row['id'] not in table,'duplicate CSV id');table[row['id']]=row
        require(set(table)==set(ids),'unmatched CSV targets')
        for j in jobs:
            t=table[j['id']];require(t['old']==j['old'],'wrong term mapping')
            j['target']={k:t[k] for k in langs}
    svg=source.suffix.lower()=='.svg'
    for j in jobs:
        require(j['object'] and j['old'],'missing source evidence')
        require(j.get('action','replace') in ('delete','replace'),'unknown action')
        if j.get('action')=='delete':
            require(j.get('authorization') and not any(j.get('target',{}).values()) and not svg,'explicit PNG deletion only')
            j['boxes']=[]
        else:
            for k in langs:require(j['target'][k],'empty target')
    refs={}
    if svg:
        require(b'<!ENTITY' not in raw,'unsafe input')
        root=ET.fromstring(raw)
        require(root.tag=='{'+NS+'}svg','use SVG namespace')
        parents={ch:p for p in root.iter() for ch in p}
        original=render(root)
        w,h=original.size
        require(list(map(float,root.get('viewBox','').replace(',',' ').split()))==[0,0,w,h],'need 1:1 viewBox')
        for j in jobs:
            elems=[e for e in root.iter() if e.get('id')==j['id']]
            require(len(elems)==1,'missing or duplicate text id')
            e=elems[0]
            require(e.tag=='{'+NS+'}text' and ''.join(e.itertext())==j['old'],'source literal mismatch')
            p=e
            while p is not root:
                require(not any(p.get(k) for k in ('transform','style','class','clip-path','filter')),'resolve CSS or transforms first')
                p=parents[p]
            refs[j['id']]=e
            e.set('visibility','hidden')
        saved=[]
        for e in refs.values():
            saved.append((e,e.text,list(e)));e.text=None;e[:]=[]
        canvas=render(root)
        for e,t,kids in saved:
            e.attrib.pop('visibility');e.text=t;e.extend(kids)
    else:
        original=Image.open(source).convert('RGBA');w,h=original.size;canvas=original.copy()
    protected=c.get('protected',[])
    for b in protected:valid(b,w,h)
    for j in jobs:
        for b in [j['erase'],*j['boxes']]:valid(b,w,h)
        require(not any(overlap(j['erase'],a) for a in protected),'erase hits protected region')
    reserved=[j['erase'] for j in jobs if j.get('action')=='delete']
    chosen=assign([j for j in jobs if j.get('action')!='delete'],langs,protected+reserved)
    erasures=[j['erase'] for j in jobs]
    m=mask((w,h),erasures)
    if svg:outside(original,canvas,m)
    else:
        if 'mask' in c:
            exact=Image.open(base/c['mask']).convert('L')
            require(exact.size==m.size and not ImageChops.subtract(exact,m).getbbox(),'mask outside allowance')
            for j in jobs:
                require(exact.crop(j['erase']).getbbox(),'empty edit mask '+j['id'])
            m=exact
        if 'clean_plate' in c:
            plate=Image.open(base/c['clean_plate']).convert('RGBA')
            require(plate.size==canvas.size,'unaligned plate');canvas.paste(plate,(0,0),m)
        else:
            require(c.get('confirmed_flat') is True,'provide reviewed clean_plate')
            canvas.paste(Image.new('RGBA',canvas.size,c['background']),(0,0),m)
    outside(original,canvas,m)
    audit=[]
    for j in jobs:
        if j.get('action')=='delete':
            require(any(ch.getbbox() for ch in ImageChops.difference(original.crop(j['erase']),canvas.crop(j['erase'])).split()),'no deletion detected')
            audit.append(dict(id=j['id'],object=j['object'],old=j['old'],action='delete',authorization=j['authorization'],erase=j['erase'],target={},lines=[]))
            continue
        box,lines=chosen[j['id']]
        previous=canvas.crop(box)
        ink=paint(canvas,j,lines,box)
        from PIL import ImageColor
        foreground=ImageColor.getcolor(j['color'],'RGBA')
        require(foreground[3]>0,'invisible foreground')
        colors=previous.getcolors(1)
        if colors and colors[0][1][3]==255:
            bg=colors[0][1]
            def luminance(rgb):
                return sum(w*(v/3294.6 if v<=10 else ((v/255+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),rgb))
            fg=Image.alpha_composite(Image.new('RGBA',(1,1),bg),Image.new('RGBA',(1,1),foreground)).getpixel((0,0))
            lo,hi=sorted((luminance(bg),luminance(fg)))
            require((hi+.05)/(lo+.05)>=j.get('min_contrast',3),'check label contrast '+j['id'])
        require(any(ch.getbbox() for ch in ImageChops.difference(previous,canvas.crop(box)).split()),'no visible ink change')
        expected={k:j['target'][k] for k in langs}
        for k,t in expected.items():
            require(''.join(a['fragment'] for a in lines if a['lang']==k)==t,'text lost')
        if svg:
            e=refs[j['id']]
            for a in ('x','y','dx','dy','rotate','lengthAdjust','textLength','text-anchor','dominant-baseline'):
                e.attrib.pop(a,None)
            e.text=None;e[:]=[];e.set('text-anchor','start');e.set('fill',j['color'])
            e.set('font-weight','normal');e.set('font-style','normal')
            for line in lines:
                t=ET.SubElement(e,'{'+NS+'}tspan',{'x':str(line['x']),'y':str(line['baseline']),'font-family':line['font'],'font-size':str(line['size']),'{http://www.w3.org/XML/1998/namespace}lang':line['lang']})
                t.text=line['fragment']
        audit.append(dict(id=j['id'],object=j['object'],old=j['old'],target=expected,erase=j['erase'],box=box,ink=ink,lines=lines))
    allow=ImageChops.lighter(m,mask(canvas.size,[z['box'] for z in audit if 'box' in z]))
    outside(original,canvas,allow)
    d.mkdir(parents=True)
    if svg:
        ET.ElementTree(root).write(d/'figure.svg',encoding='utf-8')
        final=ET.parse(d/'figure.svg').getroot()
        for j in audit:
            node=next(e for e in final.iter() if e.get('id')==j['id'])
            require([e.text for e in node]==[a['fragment'] for a in j['lines']],'SVG readback')
    canvas.save(d/'figure.png')
    outside(original,Image.open(d/'figure.png').convert('RGBA'),allow)
    write(d/'labels.json',dict(case_id=c['case_id'],source=c['source'],sha256=c['sha256'],languages=langs,labels=audit,
        outside_png_changes=0,png_sha256=sha((d/'figure.png').read_bytes()),review='verify objects, glyphs, residual text and final SVG renderer'))
    print('PASS',len(audit),'labels',langs,'literal check and PNG outside regions unchanged')
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
