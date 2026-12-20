"""Independent readback against authorized CSV. Produce enlarged before/after crops."""
from labels import *
from PIL import ImageOps
import itertools

def proof(plan,d):
    c=read(plan);base=plan.parent;raw=(base/c['source']).read_bytes()
    require(sha(raw)==c['sha256'],'changed source')
    a=read(d/'labels.json')
    require((a['case_id'],a['languages'],a['sha256'])==(c['case_id'],c['languages'],c['sha256']),'case or variant')
    rows={j['id']:j for j in c['labels']}
    require(len(rows)==c['count']==len(a['labels']) and set(rows)=={z['id'] for z in a['labels']},'coverage')
    if 'table' in c:
        with (base/c['table']).open(encoding='utf-8-sig',newline='') as f:
            terms=list(csv.DictReader(f))
        require(len(terms)==len(rows) and set(rows)=={r['id'] for r in terms},'CSV mismatch')
        for r in terms:
            require(rows[r['id']]['old']==r['old'],'source text')
            rows[r['id']]['target']=r
    path=d/'figure.png'
    after=Image.open(path).convert('RGBA')
    require(a['png_sha256']==sha(path.read_bytes()),'modified PNG')
    is_svg=c['source'].lower().endswith('.svg')
    if is_svg:
        src=ET.fromstring(raw);dst=ET.parse(d/'figure.svg').getroot()
        before=render(src)
        for uid in rows:
            def one(root):
                nodes=[n for n in root.iter() if n.get('id')==uid]
                require(len(nodes)==1,'ID collision')
                return nodes[0]
            x,y=one(src),one(dst)
            require(x.tag==y.tag=='{'+NS+'}text','non-text target')
            require(''.join(x.itertext())==rows[uid]['old'],'old text')
            require(''.join(y.itertext())==''.join(rows[uid]['target'][k] for k in c['languages']),'SVG text')
            x.clear();y.clear()
        require(ET.tostring(src)==ET.tostring(dst),'non-target SVG alteration')
    else:before=Image.open(base/c['source']).convert('RGBA')
    # Independent re-execution catches stale files or edits inside allowed rectangles.
    import tempfile
    with tempfile.TemporaryDirectory() as scratch:
        replica=Path(scratch)/'replay'
        run(plan,replica)
        require(read(replica/'labels.json')['labels']==a['labels'],'audit differs from replay')
        with Image.open(replica/'figure.png') as expected:
            require(expected.size==after.size and expected.convert('RGBA').tobytes()==after.tobytes(),'PNG differs from replay')
    allow=[];taken=[]
    for n,z in enumerate(a['labels']):
        row=rows[z['id']]
        if row.get('action')=='delete':
            require(z['action']=='delete' and z['authorization']==row['authorization'] and z['erase']==row['erase'] and not z['lines'],'wrong deletion')
            if c.get('confirmed_flat') and 'clean_plate' not in c:
                area=after.crop(z['erase'])
                blank=Image.new('RGBA',area.size,c['background'])
                require(blank.tobytes()==area.tobytes(),'residual pixels in flat deletion '+z['id'])
            allow.append(z['erase'])
            before.crop(z['erase']).save(d/f'before-{n}.png')
            after.crop(z['erase']).save(d/f'after-{n}.png')
            continue
        require(z['box'] in row['boxes'] and z['erase']==row['erase'],'unauthorized region')
        require(not any(overlap(z['box'],b) for b in taken+c.get('protected',[])),'collision')
        taken.append(z['box']);allow.extend([z['box'],z['erase']])
        require([lang for lang,_ in itertools.groupby(r['lang'] for r in z['lines'])]==c['languages'],'order')
        for k in c['languages']:
            require(''.join(r['fragment'] for r in z['lines'] if r['lang']==k)==row['target'][k],'literal drift')
        l,t,r,b=z['box'];x,y,u,v=z['erase']
        region=(min(l,x),min(t,y),max(r,u),max(b,v))
        old,new=[im.crop(region) for im in [before,after]]
        sheet=Image.new('RGB',(old.width*2+6,old.height),'#999999')
        sheet.paste(old,(0,0));sheet.paste(new,(old.width+6,0))
        sheet.resize((sheet.width*2,sheet.height*2),Image.Resampling.NEAREST).save(d/f'proof-{n}.png')
    outside(before,after,mask(before.size,allow))
    print('PASS: exact version, labels, region and source checks;',len(rows),'proof crops')
if __name__=='__main__':proof(Path(sys.argv[1]),Path(sys.argv[2]))
