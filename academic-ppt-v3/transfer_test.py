from deck import *
from links import excerpt,audit_links
from copy import deepcopy
from guard import run
def test():
    job=read('two.json')
    write('material.json',{'pilot':[{'results':'Table 1. A 14 min, B 10 min'}],'other':'No result'})
    src='pair/presentation.pptx'
    d=Presentation(src)
    job.update(required_sources={'pilot':'material.json'},starting_deck=src)
    for i,p in enumerate(job['pages'],1):
        p['from_slides']=[dict(slide=i,reason='Reapply template',keep_notes=True,keep_ids=[x.shape_id for x in d.slides[i-1].shapes])]
        p['evidence'][0].update(source='material.json',pointer='/pilot/0/results',source_id='pilot')
    write('adapt.json',job)
    build('adapt.json','adapt')
    assert not read('adapt/version.json')['issues']
    assert excerpt(dict(source=src,page=1,shape_id='notes'))==job['pages'][0]['notes']
    print('PASS JSON, notes, chart and template replay')
    for fault,expected in [('pointer','quote'),('omit','unmapped slide'),('drop','uncovered source'),('note','notes changed'),('chart','lost content'),('id','source mismatch')]:
        c=deepcopy(job);s=Presentation('adapt/presentation.pptx')
        p=c['pages'][0]
        if fault=='pointer':p['evidence'][0]['pointer']='/other'
        if fault=='omit':p['from_slides']=[]
        if fault=='drop':c['required_sources']['missing']='example.txt'
        if fault=='note':s.slides[0].notes_slide.notes_text_frame.text='Changed'
        if fault=='chart':
            from pptx.chart.data import CategoryChartData
            data=CategoryChartData();data.categories=['A','B'];data.add_series('Median',[10,14])
            s.slides[1].shapes[-1].chart.replace_data(data)
        if fault=='id':c['required_sources']['pilot']='values.csv'
        o=Path('broken')/fault;o.mkdir(parents=True,exist_ok=True)
        s.save(str(o/'presentation.pptx'));write(o/'plan.json',c)
        flags=run(o/'plan.json',o)
        assert expected in str(flags),(fault,flags)
        print('PASS',fault)
if __name__=='__main__':test()
