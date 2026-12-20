from template import *
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
import contextlib,io

def faults():
    for key in ('clean','font','color','crop','stretch','offslot','chart','footer','overlap','long','missing'):
        d=Presentation('standard/presentation.pptx')
        p=read('standard.json')
        s=d.slides[1];title=s.shapes.title;run=title.text_frame.paragraphs[0].runs[0]
        if key=='font':run.font.size=Pt(17)
        if key=='color':run.font.color.rgb=RGBColor(255,255,255)
        if key=='offslot':s.shapes[-1].left=Pt(10)
        if key=='chart':
            data=CategoryChartData();data.categories=['A','B'];data.add_series('Median',[99,10])
            s.shapes[-1].chart.replace_data(data)
        if key=='footer':p['required_footer']='Lab meeting'
        if key=='overlap':title.top=Pt(160)
        if key=='long':run.text='Median wait '*35
        if key=='missing':title._element.getparent().remove(title._element)
        if key in ('crop','stretch'):
            x=s.shapes[-1];x._element.getparent().remove(x._element)
            Image.new('RGB',(600,300),'navy').save('fixture.png')
            pic=s.shapes.add_picture('fixture.png',Pt(36),Pt(140),Pt(648),Pt(324 if key=='crop' else 170))
            if key=='crop':pic.crop_right=.25
            p['pages'][1]['blocks'][1]=dict(ph=1,image='fixture.png')
        write('fixture.json',p);d.save('fixture.pptx')
        with contextlib.redirect_stdout(io.StringIO()):audit('fixture.json','fixture.pptx','fixture-report.json')
        a=read('fixture-report.json')
        flags=a['issues']+[v for r in a['pages'] for v in r['review']]
        print(key,flags)
        yield key,flags
if __name__=='__main__':
    if not Path('standard.json').exists():import test_template
    results=dict(faults())
    write('observed.json',results)
    for k,expected in zip(results,['','title size','verify contrast','crop','stretch','media drift','chart values','missing footer','review overlap','possible overflow','missing text slot']):
        assert expected in str(results[k]),k
    assert not results['clean']
    from repair import restore
    src=Presentation('error.pptx')
    ids=[f'{i}:{s.shapes.title.shape_id}' for i,s in enumerate(src.slides,1)]
    import tempfile
    with tempfile.TemporaryDirectory(dir='.') as tmp:
        dest=str(Path(tmp)/'fixed.pptx')
        restore('wide.json','error.pptx',dest,*ids)
        report=read(dest+'.audit.json')
        assert not report['issues'] and not any(p['review'] for p in report['pages'])
    print('10 faults, clean control and title repair passed')

