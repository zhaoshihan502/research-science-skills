"""Literal strings, measured glyphs and bounded layout. No translation."""
from PIL import Image,ImageFont,ImageDraw
from functools import lru_cache
import re,math

def require(ok,msg):
    if not ok:raise ValueError(msg)

@lru_cache(128)
def face(path,idx,size):
    return ImageFont.truetype(path,size,index=idx)

def glyph(font,char):
    m=font.getmask(char)
    return m.size,bytes(m)

def verify(font,s):
    missing=glyph(font,chr(0x10ffff))
    bad=[f'U+{ord(ch):04X}' for ch in set(s) if not ch.isspace() and (glyph(font,ch)==missing or not font.getmask(ch).getbbox())]
    require(not bad,'missing or unsupported glyphs '+','.join(sorted(bad)))

def chunks(s,locks):
    require(s and s==s.strip() and s.isprintable() or (s and s==s.strip() and all(ch.isprintable() or ch in '\u00a0\u202f' for ch in s)),'check whitespace and controls')
    stops={0,len(s)}
    for i in range(1,len(s)):
        a,b=s[i-1],s[i]
        if a==' ' or (b!=' ' and re.search('[\u3400-\u9fff]',a+b) and b not in '，。；：、！？）】》%℃' and a not in '（【《'):
            stops.add(i)
    # Preserve quantities and their units without rewriting any characters.
    unit=r'(?:[fpnumµμkMGTcda]?(?:g|mol|m|L|l|s|Pa|Hz|V|A|W|J|K|N|M|F|Bq|Gy|eV)|°[CF]|℃|%|min|h|rpm|mmHg|Da|kDa)(?:[²³⁻⁰¹⁴⁵⁶⁷⁸⁹]+|\^[-−]?\d+)?'
    quantity=r'[±+−-]?\d+(?:[.,]\d+)?(?:[eE][+−-]?\d+)?(?: *± *\d+(?:\.\d+)?)? +'+unit+r'(?:[ /·]'+unit+r')*(?![a-zA-Z])'
    for m in re.finditer(quantity,s):
        stops.difference_update(range(m.start()+1,m.end()))
    for i in list(stops):
        if 0<i<len(s) and (s[i] in '.,;:!?)]，。；：、！？）】》' or s[i-1] in '([（【《' or s[i] in '\u00a0\u202f' or s[i-1] in '\u00a0\u202f'):stops.discard(i)
    for t in locks:
        require(t and t in s,'protected phrase not found: '+t)
        for m in re.finditer(re.escape(t),s):
            stops.difference_update(range(m.start()+1,m.end()))
    return sorted(stops)

def width(f,t):
    a,_,b,_=f.getbbox(t,anchor='ls')
    return max(b,f.getlength(t))-min(0,a)

def wrap(s,stops,f,w,limit):
    # Optimize the raggedness for the smallest feasible line count.
    states={0:(0,[])}
    for _ in range(limit):
        nxt={}
        for i,(cost,lines) in states.items():
            for j in stops:
                if j<=i:continue
                part=s[i:j]
                length=width(f,part.rstrip(' '))
                if length>w:break
                score=cost+(w-length)**2
                if j not in nxt or score<nxt[j][0]:nxt[j]=(score,lines+[part])
        if len(s) in nxt:return nxt[len(s)][1]
        states=nxt
    return None

def fit(job,parts,box,size):
    x,y,r,b=box
    pad=job.get('padding',3);w=r-x-2*pad
    lines=[];total=0
    for lang,t,stops in parts:
        fs=round(size*job.get('ratio',{}).get(lang,1))
        if fs<job['minimum']:return
        font=face(job.get('fonts',{}).get(lang,job['font']),job.get('index',0),fs)
        texts=wrap(t,stops,font,w,job.get('max_lines',4))
        if not texts:return
        for text in texts:
            raw=text.rstrip(' ')
            a,top,right,bot=font.getbbox(raw,anchor='ls')
            gap=max(2,math.ceil(fs*.24)) if lines else 0
            if lines and lines[-1]['lang']!=lang:gap+=max(2,fs//6)
            offset={'left':x+pad,'center':(x+r-right+a)//2,'right':r-pad-(right-a)}[job.get('align','center')]
            total+=gap
            lines.append(dict(lang=lang,fragment=text,visible=raw,x=offset-a,baseline=total-top,size=fs,font=font.getname()[0]))
            total+=bot-top
    if total>b-y-2*pad:return
    for row in lines:row['baseline']+=y+(b-y-total)//2
    return lines

def layout(job,langs):
    parts=[]
    for lang in langs:
        t=job['target'][lang]
        verify(face(job.get('fonts',{}).get(lang,job['font']),job.get('index',0),job['preferred']),t)
        parts.append((lang,t,chunks(t,job.get('locks',{}).get(lang,[]))))
    require(0<job['minimum']<=job['preferred'],'size bounds')
    options=[]
    for box in job['boxes']:
        for size in range(job['preferred'],job['minimum']-1,-1):
            lines=fit(job,parts,box,size)
            if lines:
                options.append((box,lines));break
    require(options,'no safe fit for '+job['id']+'; expand authorized space or adjust breaks')
    return sorted(options,key=lambda z:-z[1][0]['size'])

def paint(canvas,job,lines,box):
    layer=Image.new('RGBA',canvas.size)
    pen=ImageDraw.Draw(layer)
    for row in lines:
        f=face(job.get('fonts',{}).get(row['lang'],job['font']),job.get('index',0),row['size'])
        verify(f,row['visible'])
        pen.text((row['x'],row['baseline']),row['visible'],anchor='ls',font=f,fill=job['color'])
    ink=layer.getbbox()
    require(ink and all(a<=v for a,v in zip(box[:2],ink[:2])) and all(v<=b for v,b in zip(ink[2:],box[2:])),'ink overflow')
    canvas.alpha_composite(layer)
    return ink
