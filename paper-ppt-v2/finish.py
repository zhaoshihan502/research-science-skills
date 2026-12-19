"""Refresh the review from actual outputs, then assemble a contract draft."""
from deck import *
from guard import run
from proof import review
def finish(case,plan,folder,signoff):
    o=Path(folder);j=read(plan);c=read(case);r=read(signoff)
    if j['case_id']!=c['case_id']:raise ValueError('wrong case')
    f=o/j.get('filename','presentation.pptx');b=f.with_suffix('.pdf')
    errors=[];checks={}
    flags=run(plan,o)
    version=read(o/'version.json')
    checks['deck_matches_build']=version['deck']==digest(f)
    checks['version_reviewed']=r.get('pptx_sha256')==digest(f)
    checks['pdf_verified']=False
    if b.exists():
        try:
            verify(str(f));review(str(b),o/'typography.json')
            d=Presentation(str(f))
            with pdf.open(b) as doc:
                checks['pdf_verified']=r.get('pdf_sha256')==digest(b) and all(abs(p.rect.width-d.slide_width/12700)<2 and abs(p.rect.height-d.slide_height/12700)<2 for p in doc)
            flags.extend(read(o/'render-check.json')['review'])
            for p in read(o/'typography.json')['pages']:
                if p['review']:flags.append([p['page'],p['review']])
        except Exception as ex:errors.append(str(ex))
    else:errors.append('PDF missing')
    checks['flags_resolved']=not (flags or version['issues']) or bool(r.get('resolutions'))
    checks['human_or_agent_review']=all(r.get(k) is True for k in ('science','template','timing','render','coverage'))
    pages=read(o/'review.json')['pages']
    checks['page_metadata']=all(p['role'] and p['sources'] and p['claim'] for p in pages)
    errors.extend(r.get('exceptions',[]))
    errors.extend(k for k,v in checks.items() if not v)
    result=dict(case_id=c['case_id'],editable_source=f.name,export_artifact=b.name if b.is_file() else None,
                content_map=pages,compliance_checks=checks,exceptions=errors,changes=j['changes'],
                sources='evidence.json',uncertainty=errors)
    for key,value in r.get('extra',{}).items():result.setdefault(key,value)
    fields=c.get('output_contract',[])
    if isinstance(fields,dict):fields=fields.get('required',list(fields.get('properties',fields)))
    for k in fields:
        if isinstance(k,str) and k!='status' and k not in result:errors.append('missing field '+k)
    result['status']='partial' if errors else 'success'
    write(o/'result.json',result);write(o/'signoff.json',r);write(o/'plan.json',j)
    print(result['status'],errors)
if __name__=='__main__':finish(*sys.argv[1:])