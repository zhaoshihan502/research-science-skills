"""Prepare model briefs and a cross-figure proof sheet. Never sends data."""
import json,sys,hashlib
from pathlib import Path

def briefs(path):
    spec=json.loads(path.read_text(encoding='utf-8-sig'))
    base=spec['reference_rules']
    out=[]
    seen=set()
    for a in spec['objects']:
        k=a['id']
        if k in seen:raise ValueError('one master per object')
        seen.add(k)
        if a['mode']=='reuse':
            if not a.get('source'):raise ValueError('missing exact master')
            continue
        if a['mode'] not in ['generate','edit'] or not a['invariants'] or not a['allowed']:
            raise ValueError('specify permitted edits and invariants')
        body='\n'.join(['Create one isolated reusable scientific figure component. Output one object only.',
            'Object and view: '+a['description'],'Series style, fixed across calls: '+base,
            'Preserve exactly: '+a['invariants'],'Only permitted changes: '+a['allowed'],
            'Leave the background transparent. Keep the entire silhouette inside the frame.',
            'No labels, lettering, panel border, arrows, legend, watermark, duplicate objects or invented details.',
            'Do not copy surrounding stages from references. Match the approved master scale and lighting.'])
        out.append(dict(id=k,mode=a['mode'],references=a['references'],prompt=body,
                        prompt_sha256=hashlib.sha256(body.encode()).hexdigest()))
    print(json.dumps(out,ensure_ascii=False,indent=2))

def sheet(d):
    from PIL import Image,ImageDraw
    audit=json.loads((d/'audit.json').read_bytes())
    out=Image.new('RGB',(920,260*((len(audit)+1)//2)),'#e8edf1')
    pen=ImageDraw.Draw(out)
    for i,b in enumerate(audit.values()):
        p=(d/b['file']).with_suffix('.png')
        if hashlib.sha256(p.read_bytes()).hexdigest()!=b['preview_sha256']:raise ValueError('preview changed')
        x=i%2*460;y=i//2*260
        pen.rectangle((x+8,y+8,x+451,y+251),fill='white')
        pen.text((x+18,y+12),p.stem,fill='#173653')
        with Image.open(p) as im:
            im=im.convert('RGBA');im.thumbnail((424,208))
            out.paste(im,(x+230-im.width//2,y+140-im.height//2),im)
    out.save(d/'proof.png')
if __name__=='__main__':
    (sheet if sys.argv[1]=='sheet' else briefs)(Path(sys.argv[2]))
