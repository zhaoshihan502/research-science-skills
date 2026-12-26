"""Run in the working directory, never writes to the inputs or signs off automatically."""
from deck import *
from finish import finish
def stage(action,case,plan,out):
    o=Path(out);o.mkdir(parents=True,exist_ok=True)
    c,j=read(case),read(plan)
    if c['case_id']!=j['case_id']:raise ValueError('case_id mismatch')
    if j.get('filename','presentation.pptx')!='presentation.pptx':raise ValueError('expected presentation.pptx')
    a=o/'presentation.pptx';b=o/'presentation.pdf'
    if action=='build':
        if a.exists() or b.exists():raise FileExistsError('Use an empty version directory')
        build(plan,o)
    if not a.exists():raise FileNotFoundError(a)
    errors=[]
    if action in ('build','render'):
        try:render(a)
        except Exception as ex:errors.append('render: '+str(ex))
    elif action!='inspect':raise ValueError('build, render or inspect')
    hashes=dict(pptx_sha256=digest(a),pdf_sha256=digest(b) if b.exists() and not errors else None)
    review=dict(hashes,exceptions=errors,additional_fields={},sources_checked=False,visual_checked=False,scope_checked=False,template_checked=False)
    t=o/'pending.json';write(t,review)
    finish(case,plan,t,o)
    print('Review coverage.json, review.json, typography.json and slide images. Copy pending.json to work/reviewer.json. Sign only after review.')
if __name__=='__main__':stage(*sys.argv[1:])
