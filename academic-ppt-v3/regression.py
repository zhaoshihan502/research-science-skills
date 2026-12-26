"""Synthetic acceptance tests. Run from an empty directory."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
from zipfile import ZipFile
from pptx.chart.data import CategoryChartData
from finish import finish
from deck import *
import check
j=read('two.json');src='pair/presentation.pptx'
write('case.json',{'case_id':j['case_id'],'output_contract':['case_id','status','editable_source','export_artifact','content_map','compliance_checks','exceptions']})
write('reviewer.json',{})
def test(name,expected,job,d):
    o=Path(name);o.mkdir()
    d.save(o/'presentation.pptx');write(o/'plan.json',job)
    with redirect_stdout(io.StringIO()):finish('case.json',o/'plan.json','reviewer.json',o)
    r=read(o/'result.json')
    flags=read(o/'review.json')['flags']
    assert r['status']=='partial' and 'pdf' in r['exceptions']
    assert expected in str(flags) if expected else not flags,(name,flags)
    print('PASS',name)

for name,expected in [('clean',None),('swap','binding'),('chart','chart values'),('notes','timing'),('overlap','review overlap'),
 ('locator','locator'),('title','title mismatch'),('no_notes','missing notes'),('unit','axis unit'),
 ('category','categories'),('sheet','sheet Median'),('overflow','possible overflow'),('unit_text','quantity')]:
    job=deepcopy(j);d=Presentation(src);s=d.slides[1];ch=s.shapes[-1].chart
    if name in ['category','chart']:
        data=CategoryChartData();data.categories=['B','A'] if name=='category' else ['A','B']
        data.add_series('Median',[99,10] if name=='chart' else [14,10]);ch.replace_data(data)
    if name=='sheet':
        part=ch.part.chart_workbook.xlsx_part
        buf=io.BytesIO()
        with ZipFile(io.BytesIO(part.blob)) as z,ZipFile(buf,'w') as out:
            for k in z.namelist():
                raw=z.read(k)
                if k=='xl/worksheets/sheet1.xml':raw=raw.replace(b'<v>14</v>',b'<v>99</v>')
                out.writestr(k,raw)
        part.blob=buf.getvalue()
    if name=='swap':d.slides[0].placeholders[1].text='A 10 min; B 14 min'
    if name=='notes':s.notes_slide.notes_text_frame.text='More words. '*500
    if name=='overlap':s.shapes.title.top=s.shapes[-1].top
    if name=='locator':job['pages'][0]['evidence'][0]['locator']='Table 999'
    if name=='title':s.shapes.title.text='Group A had the shorter wait'
    if name=='no_notes':s.notes_slide.notes_text_frame.text=''
    if name=='unit':ch.value_axis.axis_title.text_frame.text='Wait (seconds)'
    if name=='overflow':s.shapes.title.text='Observed medians '*40
    if name=='unit_text':d.slides[0].placeholders[1].text='A 14 ms'
    test(name,expected,job,d)

j.update(mode='edit',base=src)
for p in j['pages']:
    p['chart_sources']=[b for b in p['blocks'] if 'chart' in b]
    p['blocks']=[]
title=Presentation(src).slides[0].shapes.title
j['pages'][0].update(allowed_ids=[title.shape_id],claim='Median wait was lower in B',blocks=[dict(ph=0,text='Median wait was lower in B')])
write('local.json',j);build('local.json','local')
assert not read('local/version.json')['issues']
assert not read('local/changes.json')['pages'][1]['changed']
assert all(not p['notes_changed'] for p in read('local/changes.json')['pages'])
print('PASS isolated edit')
d=Presentation('local/presentation.pptx')
d.slides[1].notes_slide.notes_text_frame.text+=' changed'
test('protected','protected notes',j,d)
d=Presentation('local/presentation.pptx')
d.slides[1].shapes.title.text='Unauthorized'
test('scope','scope mismatch',j,d)