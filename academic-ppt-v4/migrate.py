"""Resolve explicit source references into a reproducible target-template plan."""
from deck import *
from pptx.enum.shapes import MSO_SHAPE_TYPE
from template import resolve
from revise import snapshot
def prepare(src,dst):
    c=read(src)
    if c['mode']!='new':raise ValueError('for template migrations only')
    f=c['starting_deck']
    if digest(f)!=c['starting_sha256']:raise ValueError('stale source deck')
    d=Presentation(f);log=[]
    assets=Path(dst).parent/'assets'
    for i,p in enumerate(c['pages'],1):
        def route(n):
            matches=[r for r in p['from_slides'] if r['slide']==n and r.get('reason')]
            if not 1<=n<=len(d.slides) or len(matches)!=1:raise ValueError(('missing or ambiguous origin',i,n))
            return matches[0],d.slides[n-1]
        if 'notes_from' in p:
            r,s=route(p['notes_from'])
            if not s.has_notes_slide or not s.notes_slide.notes_text_frame:raise ValueError('missing original notes')
            p['notes']=s.notes_slide.notes_text_frame.text
            r['keep_notes']=True
        for b in p['blocks']:
            if 'take' not in b:continue
            n,k=b.pop('take');r,s=route(n)
            xs=[x for x in s.shapes if x.shape_id==k]
            if len(xs)!=1:raise ValueError(('missing object',n,k))
            x=xs[0]
            if any(v in b for v in ('text','image','table')):raise ValueError('conflicting content')
            if x.has_chart:
                from integrity import verify_chart
                if 'chart' not in b or list(verify_chart(x.chart,b)):raise ValueError('source chart must match verified CSV')
                kind='chart'
            elif 'chart' in b:raise ValueError('wrong source type')
            elif x.shape_type==MSO_SHAPE_TYPE.PICTURE:
                if x.rotation or any([x.crop_left,x.crop_top,x.crop_right,x.crop_bottom]):raise ValueError('inspect crop/rotation manually')
                assets.mkdir(exist_ok=True)
                dest=assets/(hashlib.sha256(x.image.blob).hexdigest()+'.'+x.image.ext)
                dest.write_bytes(x.image.blob);b['image']=str(dest);kind='image'
            elif x.has_table:
                if any(t.is_spanned or t.is_merge_origin for t in x.table.iter_cells()):raise ValueError('merged table requires review')
                b['table']=[[t.text for t in row.cells] for row in x.table.rows];kind='table'
            elif x.has_text_frame and x.text.strip():
                if x._element.xpath('.//a:hlinkClick|.//a:fld|.//a:rPr[@baseline]'):raise ValueError('preserve special formatting manually')
                b['text']=x.text;kind='body'
            else:raise ValueError('unsupported object')
            if 'box' not in b:b.setdefault('slot',kind)
            ids=r.setdefault('keep_ids',[])
            if k not in ids:ids.append(k)
            log.append(dict(old_slide=n,old_id=k,target_slide=i,kind=kind,reason=r['reason']))
    temp=str(dst)+'.resolved.json';write(temp,c);resolve(temp,dst)
    write(str(dst)+'.migration.json',log)
if __name__=='__main__':prepare(*sys.argv[1:])
