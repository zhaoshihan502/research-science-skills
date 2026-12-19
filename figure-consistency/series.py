"""Build editable figures from a verified inventory and a shared, versioned style."""
import sys,json,hashlib,base64,math,re,shutil
from pathlib import Path
from xml.etree import ElementTree as E
from itertools import combinations
from copy import deepcopy

def check(b,msg):
    if not b:raise ValueError(msg)
def key(k):
    check(re.fullmatch('[A-Za-z][A-Za-z0-9_-]*',k),'unsafe ID '+k)
    return k
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2).encode()
def put(path,x):path.write_bytes(blob(x))
def child(p,tag,**args):
    return E.SubElement(p,tag,{k.replace('_','-'):str(v) for k,v in args.items()})
def color(s):
    check(re.fullmatch('#[0-9a-fA-F]{6}',s),'use hex color')
    return s
def overlap(a,b):
    x,y,w,h=a;X,Y,W,H=b
    return min(x+w,X+W)>max(x,X) and min(y+h,Y+H)>max(y,Y)

def asset(folder,a):
    p=folder/a['file'];raw=p.read_bytes()
    check(a['source'] and a['role'],'source and role required')
    check(a.get('sha256',sha(raw))==sha(raw),'asset changed '+p.name)
    a['sha256']=sha(raw)
    if p.suffix.lower()=='.svg':
        check(b'<!' not in raw,'use clean standalone paths')
        v=E.fromstring(raw)
        box=list(map(float,v.attrib['viewBox'].replace(',',' ').split()))
        check(len(box)==4 and min(box[2:])>0,'bad viewBox')
        for el in v.iter():
            el.tag=el.tag.split('}')[-1]
            check(el.tag in 'svg g path rect circle ellipse line polygon polyline title desc'.split(),'flatten unsupported asset '+el.tag)
            for k,val in list(el.attrib.items()):
                if k in ('id','width','height') and el is v:del el.attrib[k];continue
                if k=='id':del el.attrib[k];continue
                check(k in 'viewBox d fill stroke stroke-width fill-rule stroke-linecap stroke-linejoin opacity fill-opacity stroke-opacity cx cy r rx ry x y width height x1 x2 y1 y2 points transform'.split() and not re.search(r'url|javascript|@',val,re.I),'unsafe or unsupported '+k)
        return box,v
    ext=p.suffix.lower()
    check(ext in ['.png','.jpg','.jpeg'],'use png/jpeg/svg')
    from PIL import Image
    with Image.open(p) as im:
        w,h=im.size;fmt=im.format;im.verify()
    check(fmt in ['JPEG','PNG'],'bad raster')
    return [0,0,w,h],'data:image/'+fmt.lower()+';base64,'+base64.b64encode(raw).decode()

def build(f,s,bank):
    W,H=f['size'];check(min(W,H)>0,'canvas')
    svg=E.Element('svg',xmlns='http://www.w3.org/2000/svg',viewBox=f'0 0 {W} {H}',width=str(W),height=str(H))
    svg.set('xmlns:xlink','http://www.w3.org/1999/xlink')
    if s['background']!='none':child(svg,'rect',width=W,height=H,fill=color(s['background']))
    nodes=f['nodes']; ids=[key(n['id']) for n in nodes]
    check(len(set(ids))==len(ids)==f['count'],'node count or identity')
    check(f['orientation'] in ('LR','RL','TB','BT','free'),'orientation')
    if f['orientation']!='free':
        j=int(f['orientation'] in ['TB','BT'])
        seq=[n['box'][j]+n['box'][j+2]/2 for n in nodes]
        check(all((b-a)*(1 if f['orientation'] in ['LR','TB'] else -1)>0 for a,b in zip(seq,seq[1:])),'orientation changed')
    boxes=[];links=[];warn=[]
    for i,e in enumerate(f['edges']):
        src,dst=e['from'],e['to']
        check(src in ids and dst in ids,'unknown endpoint')
        pts=e['points'];check(len(pts)>=2 and all(0<=x<=W and 0<=y<=H for x,y in pts),'route')
        for k,(x,y) in [(src,pts[0]),(dst,pts[-1])]:
            X,Y,w,h=nodes[ids.index(k)]['box']
            check(X-1<=x<=X+w+1 and Y-1<=y<=Y+h+1,'detached edge '+k)
        st=s['lines'][e['kind']];ink=color(st['color'])
        g=child(svg,'g',id='edge-'+str(i),data_from=src,data_to=dst)
        path=child(g,'polyline',points=' '.join(f'{x},{y}' for x,y in pts),fill='none',stroke=ink,stroke_width=st['width'],stroke_linejoin='round')
        if st.get('dash'):path.set('stroke-dasharray',st['dash'])
        if st['head']!='none':
            x,y=pts[-1];u,v=pts[-2];L=math.hypot(x-u,y-v);r=st['length']
            check(L>r>0,'short arrow')
            dx,dy=(x-u)*r/L,(y-v)*r/L
            def pair(sign):return f'{x-dx-sign*dy*.45},{y-dy+sign*dx*.45}'
            if st['head']=='arrow':child(g,'polygon',points=f'{x},{y} '+pair(1)+' '+pair(-1),fill=ink)
            elif st['head']=='bar':child(g,'line',x1=x-dy*.5,y1=y+dx*.5,x2=x+dy*.5,y2=y-dx*.5,stroke=ink,stroke_width=st['width'])
            else:raise ValueError('unknown head')
    for n in nodes:
        k=n['asset'];a=s['assets'][k]
        check(n['role']==a['role'],'wrong role '+n['id'])
        x,y,w,h=n['box']
        check(min(w,h)>0 and x>=0 and y>=0 and x+w<=W and y+h<=H,'node outside')
        boxes.append(n['box'])
        g=child(svg,'g',id='node-'+n['id'],data_asset=k,data_role=n['role'])
        (l,t,bw,bh),obj=bank[k]
        ratio=min(w/bw,h/bh)
        if isinstance(obj,str):
            im=child(g,'image',x=x+(w-bw*ratio)/2,y=y+(h-bh*ratio)/2,width=bw*ratio,height=bh*ratio,preserveAspectRatio='xMidYMid meet')
            im.set('xlink:href',obj)
        else:
            v=deepcopy(obj);v.tag='g';del v.attrib['viewBox']
            group=child(g,'g',transform=f'translate({x+(w-bw*ratio)/2} {y+(h-bh*ratio)/2}) scale({ratio}) translate({-l} {-t})')
            group.append(v)
        links.append(dict(figure=f['id'],**n,sha256=a['sha256'],source=a['source']))
    for i,j in combinations(range(len(boxes)),2):
        if overlap(boxes[i],boxes[j]):warn.append('check overlap '+ids[i]+' '+ids[j])
    for i,b in enumerate(f['labels']):
        x,y=b['at'];st=s['text'][b['style']];size=st['size']
        check(size>0 and 0<=x<=W and size<=y<=H,'label outside')
        text=child(svg,'text',id='label-'+str(i),x=x,y=y,font_family=st['font'],font_weight=st['weight'],font_size=size,fill=color(st['color']),text_anchor=b.get('anchor','middle'))
        text.text=b['text'];check(bool(text.text),'blank label')
        est=sum(.62 if ord(c)<128 else 1 for c in text.text)*size
        start=x-est*{'start':0,'middle':.5,'end':1}[text.get('text-anchor')]
        if start<0 or start+est>W:warn.append('check text extent '+str(i))
    actual={k:sum(n['asset']==k for n in nodes) for k in set(n['asset'] for n in nodes)}
    check(actual==f['required'],'wrong asset multiplicities')
    return E.tostring(svg,encoding='utf-8'),links,warn

def png(src,dst,scale):
    import pymupdf
    with pymupdf.open(stream=src.read_bytes(),filetype='svg') as doc:
        pix=doc[0].get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=True)
        pix.save(str(dst))
    from PIL import Image
    with Image.open(dst) as im:
        check(im.getbbox() and any(a!=b for a,b in im.getextrema()),'blank preview')
        return list(im.size)

def run(plan,out,preview=True):
    c=json.loads(plan.read_text(encoding='utf-8-sig'));s=c['style']
    check(c['case_id'] and s['revision'] and c['figures'],'missing inventory')
    bank={key(k):asset(plan.parent,a) for k,a in s['assets'].items()}
    out.mkdir(parents=True)
    folder=out/'assets';folder.mkdir()
    for k,a in s['assets'].items():
        p=plan.parent/a['file'];q=folder/(k+p.suffix.lower())
        shutil.copyfile(p,q);a['file']='assets/'+q.name
    put(out/'style.json',s);put(out/'replay.json',c)
    shutil.copyfile(__file__,out/'series.py')
    audit={};mapping=[]
    for f in c['figures']:
        k=key(f['id']);check(k.lower() not in audit,'duplicate figure')
        raw,links,warn=build(f,s,bank)
        path=out/(k+'.svg');path.write_bytes(raw)
        root=E.parse(path).getroot()
        check([n.get('data-asset') for n in root if n.get('data-asset')]==[n['asset'] for n in links],'SVG asset order')
        check([n.text for n in root if n.tag.endswith('}text')]==[b['text'] for b in f['labels']],'text changed')
        item=dict(file=path.name,sha256=sha(raw),review=warn,orientation=f['orientation'],count=len(links))
        if preview:
            dst=path.with_suffix('.png')
            item['pixels']=png(path,dst,c.get('scale',2))
            item['preview_sha256']=sha(dst.read_bytes())
        audit[k.lower()]=item;mapping.extend(links)
        put(out/'mapping.json',mapping);put(out/'audit.json',audit)
    print('Built',len(audit),'figures;',len(mapping),'placements;',sum(len(t['review']) for t in audit.values()),'review flags')
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'--svg-only' not in sys.argv)
