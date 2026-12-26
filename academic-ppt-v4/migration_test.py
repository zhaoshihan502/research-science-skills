"""Run after regression.py and transfer_test.py in the same scratch directory."""
from migrate import prepare
from revise import patch
from deck import *
from copy import deepcopy
from zipfile import ZipFile
def expect(fn,msg):
    try:fn()
    except ValueError as ex:
        assert msg in str(ex),ex
        print('PASS rejected',msg);return
    raise AssertionError(msg)
j=read('adapt.json');f=j['starting_deck'];d=Presentation(f)
target=Presentation('base.pptx')
target.slide_width=Pt(960);target.save('wide.pptx')
j.update(base='wide.pptx',starting_sha256=digest(f))
for i,p in enumerate(j['pages'],1):
    p.pop('notes');p['notes_from']=i
    p['from_slides'][0].pop('keep_ids')
    for b,x in zip(p['blocks'],d.slides[i-1].shapes):
        b.pop('text',None);b['take']=[i,x.shape_id]
write('draft.json',j);prepare('draft.json','mapped.json')
build('mapped.json','mapped')
assert not read('mapped/version.json')['issues']
final=Presentation('mapped/presentation.pptx')
assert final.slide_width==Pt(960) and final.slides[1].shapes[-1].has_chart
assert len(read('mapped.json.migration.json'))==4
print('PASS wide master, native chart, text, notes')
bad=deepcopy(j);bad['starting_sha256']='stale';write('bad.json',bad)
expect(lambda:prepare('bad.json','unused.json'),'stale source')
bad=deepcopy(j);bad['pages'][1]['blocks'][1]['unit']='s';write('bad.json',bad)
expect(lambda:prepare('bad.json','unused.json'),'source chart')
title=d.slides[0].shapes.title
par=title.text_frame.paragraphs[0];par.clear()
for text in ['Median ','wai','t time']:
    r=par.add_run();r.text=text;r.font.size=Pt(26)
d.save('split.pptx')
op=dict(page=1,id=title.shape_id,old='wait time',new='duration',reason='shorter')
def edit(src,out):
    write('op.json',dict(sha256=digest(src),edits=[op]))
    patch(src,'op.json',out)
edit('split.pptx','fixed.pptx')
assert Presentation('fixed.pptx').slides[0].shapes.title.text=='Median duration'
assert read('fixed.pptx.log.json')['untouched_parts_identical']
print('PASS split run; other parts identical')
par.runs[-1].font.bold=True;d.save('mixed.pptx')
expect(lambda:edit('mixed.pptx','reject.pptx'),'mixed run')
par.runs[-1].text='t time wait time';d.save('repeat.pptx')
expect(lambda:edit('repeat.pptx','reject.pptx'),'ambiguous')
small=Presentation(f);s=small.slides[0]
Image.new('RGB',(100,60),'navy').save('swatch.png')
pic=s.shapes.add_picture('swatch.png',Pt(100),Pt(200))
tab=s.shapes.add_table(2,2,Pt(80),Pt(280),Pt(250),Pt(80))
for row,cells in zip(tab.table.rows,[['Group','Median'],['B','10 min']]):
    for cell,txt in zip(row.cells,cells):cell.text=txt
small.save('media.pptx')
m=deepcopy(j);m.update(starting_deck='media.pptx',starting_sha256=digest('media.pptx'))
m['pages'][0]['blocks'][1:]=[dict(take=[1,pic.shape_id],box=[50,150,260,160]),dict(take=[1,tab.shape_id],box=[370,150,300,160])]
m['pages'][0]['bindings']=[]
write('media.json',m);prepare('media.json','media-plan.json');build('media-plan.json','media')
assert not read('media/version.json')['issues']
s=Presentation('media/presentation.pptx').slides[0]
assert s.shapes[-2].image.blob==pic.image.blob and s.shapes[-1].table.cell(1,1).text=='10 min'
print('PASS image bytes and editable table')
pic.crop_left=.2;small.save('cropped.pptx')
m.update(starting_deck='cropped.pptx',starting_sha256=digest('cropped.pptx'))
write('cropped.json',m)
expect(lambda:prepare('cropped.json','unused.json'),'crop/rotation')
