"""Restore title placeholder geometry only for explicitly approved slide:shape pairs."""
from template import *
from revise import snapshot

def restore(plan,source,target,*allowed):
    out=Path(target)
    if out.exists() or not allowed:raise ValueError('new destination and page:shape IDs required')
    d=Presentation(source);c=read(plan);base=Presentation(c.get('template') or c['base'])
    if (d.slide_width,d.slide_height)!=(base.slide_width,base.slide_height):raise ValueError('canvas')
    before=snapshot(d);changes=[]
    for token in sorted(set(allowed)):
        n,sid=map(int,token.split(':'))
        if n<1:raise ValueError(token)
        s=d.slides[n-1];x=s.shapes.title;p=c['pages'][n-1]
        ref=base.slide_masters[p.get('master',0)].slide_layouts[p['layout']]
        if not x or x.shape_id!=sid or fingerprint(ref.part)!=fingerprint(s.slide_layout.part):raise ValueError(token)
        expected=slots(ref)[x.placeholder_format.idx]
        transforms=x._element.xpath('./p:spPr/a:xfrm')
        if len(transforms)!=1 or transforms[0].attrib:raise ValueError('no simple geometry override')
        old=rect(x);t=transforms[0];t.getparent().remove(t)
        if rect(x)!=rect(expected):raise ValueError('inheritance failed')
        changes.append(dict(id=token,old=old,new=rect(x)))
    d.save(str(out))
    after=snapshot(Presentation(str(out)))
    def content(pages):
        return [(p['notes'],[(k,v.get('text'),v.get('cells'),v.get('series')) for k,v in p['objects'].items()]) for p in pages]
    if content(before)!=content(after):raise ValueError('reject candidate: content changed')
    write(str(out)+'.changes.json',dict(source=digest(source),candidate=digest(out),changes=changes))
    audit(plan,str(out),str(out)+'.audit.json')
if __name__=='__main__':restore(*sys.argv[1:])