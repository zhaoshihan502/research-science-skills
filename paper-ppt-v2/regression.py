"""All inputs synthetic. Run only inside an empty working folder."""
from deck import *
from guard import run
from copy import deepcopy
if Path('base.pptx').exists():raise FileExistsError('choose empty folder')
Presentation().save('base.pptx')
source='Synthetic pilot. Table 1. Median wait: A 14 min, B 10 min. No random assignment.'
Path('example.txt').write_text(source,encoding='utf8')
page=dict(layout=1,role='finding',seconds=35,claim='Group B had a shorter median wait',
 notes='Read the medians from left to right. Assignment was not random, so we cannot infer a treatment effect. Next, consider confounding.',
 evidence=[dict(source='example.txt',locator='Table 1',quote='A 14 min, B 10 min',limits='nonrandomized')],
 bindings=[dict(source=x,display=x) for x in ['A 14 min','B 10 min']],
 blocks=[dict(ph=0,text='Group B had a shorter median wait',pt=30),dict(ph=1,text='A   14 min\nB   10 min\nNonrandomized pilot (Table 1)',pt=22)])
job=dict(case_id='synthetic',base='base.pptx',mode='new',count=1,seconds=45,pages=[page],changes=['summarized pilot'])
def test(name,edit,expected):
    c=deepcopy(job);p=c['pages'][0];b=p['blocks'][1];e=p['evidence'][0]
    edit(p,b,e)
    write(name+'.json',c);build(name+'.json',name)
    flags=read(name+'/review.json')['flags']
    if expected:assert expected in str(flags),(name,flags)
    else:assert not flags,flags
    print('PASS',name)
test('baseline',lambda *a:None,None)
test('wrong-value',lambda p,b,e:b.update(text=b['text'].replace('14','99')),'quantity')
test('wrong-id',lambda p,b,e:e.update(locator='Table 999'),'locator')
test('overlap',lambda p,b,e:b.update(box=[36,22,648,90]),'review overlap')
test('long',lambda p,b,e:p.update(notes=p['notes']+' More words.'*300),'timing')
test('unit',lambda p,b,e:b.update(text=b['text'].replace('min','ms')),'quantity')
test('swapped',lambda p,b,e:b.update(text='A 10 min\nB 14 min'),'binding')
test('spoken',lambda p,b,e:p.update(notes='Wait was 90 min.'),'quantity')
test('wrong-ref',lambda p,b,e:b.update(text=b['text'].replace('Table 1','Table 2')),'citation')
test('absent',lambda p,b,e:e.update(source='absent.txt'),'source')
test('bilingual',lambda p,b,e:p.update(notes='请先比较两组的中位数，再关注非随机分组的局限。'),'')
test('zh-long',lambda p,b,e:p.update(notes='请先比较两组的中位数。'*45),'timing')
f='baseline/presentation.pptx'
d=Presentation(f);d.slides[0].placeholders[1].text='A 92 min';d.save(f)
assert 'quantity' in str(run('baseline.json','baseline'))
build('baseline.json','baseline')
print('PASS post-save mutation')
from finish import finish
with pdf.open() as book:
    book.new_page().insert_text((40,60),'Methods. No random assignment.')
    book.new_page().insert_text((40,60),source)
    book.save('paper.pdf')
extract('paper.pdf','pages')
crop('paper.pdf','2','30,30,530,100','figure.png')
j=deepcopy(job)
j['pages'][0]['evidence'][0].update(source='paper.pdf',page=2)
j['pages'][0].pop('layout')
j['pages'][0]['blocks'][0].update(slot='title')
for b in j['pages'][0]['blocks']:b.pop('ph')
from template import resolve
write('draft.json',j);resolve('draft.json','resolved.json')
build('resolved.json','pdfcase')
assert not read('pdfcase/review.json')['flags']
write('case.json',dict(case_id='synthetic',output_contract=['case_id','editable_source','export_artifact','status','content_map','compliance_checks','exceptions']))
write('reviewer.json',{})
finish('case.json','resolved.json','pdfcase','reviewer.json')
assert read('pdfcase/result.json')['status']=='partial'
j=read('resolved.json');j['pages'][0]['evidence'][0]['page']=1
write('wrongpage.json',j);build('wrongpage.json','wrongpage')
assert 'locator' in str(read('wrongpage/review.json')['flags'])
print('PASS PDF correct page, missing export, wrong page')
