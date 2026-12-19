from template import *
from copy import deepcopy
import check
c=read('two.json')
for p in c['pages']:
    p.pop('layout')
    for b in p['blocks']:
        b['slot']='title' if b.pop('ph')==0 else ('chart' if 'chart' in b else 'body')
for name in ['standard','wide']:
    d=Presentation('base.pptx')
    if name=='wide':
        d.slide_width=Pt(960)
        for l in d.slide_layouts:
            for x in l.placeholders:
                if rect(x):
                    a,b,w,h=rect(x)
                    x.left,x.top,x.width,x.height=map(Pt,(a+120,b,w,h))
    c['base']=name+'.pptx';d.save(c['base'])
    write('raw.json',c);resolve('raw.json',name+'.json')
    build(name+'.json',name)
    path=name+'/presentation.pptx'
    audit(name+'.json',path,name+'/audit.json')
    a=read(name+'/audit.json')
    assert a["pages"][0]["layout"]=="Title and Content"
    assert not a['issues'] and not any(p['review'] for p in a['pages'])
    deck=Presentation(path)
    deck.slides[0].shapes.title.left=Pt(-15)
    deck.slides[1].shapes.title.top=Pt(160)
    deck.save('error.pptx')
    audit(name+'.json','error.pptx','error.json')
    issues=read('error.json')['pages']
    assert 'outside canvas' in str(issues[0]['review']) and 'overlap' in str(issues[1]['review'])
audit('wide.json','standard/presentation.pptx','wrong.json')
assert 'canvas mismatch' in read('wrong.json')['issues']
print('template checks passed')