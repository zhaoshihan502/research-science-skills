"""Check native deliverables after author review. Never manufactures a PDF."""
from deck import *
from revise import snapshot
def finish(case,plan,review,folder):
    c,j,r=map(read,[case,plan,review]);o=Path(folder)
    if c['case_id']!=j['case_id']:raise ValueError('case mismatch')
    a=o/'presentation.pptx';b=a.with_suffix('.pdf')
    d=Presentation(str(a));snap=snapshot(d);pages=j['pages']
    errors=list(r.get('exceptions',[]))
    checks={'count':len(snap)==len(pages)==j['count'],'time':sum(x['seconds'] for x in pages)<=j['seconds'],
            'notes':all(s['notes'].strip() for s in snap),'editable_text':all(any(x['text'].strip() or 'cells' in x or 'series' in x for x in s['objects'].values()) for s in snap)}
    mapped=[]
    for i,p in enumerate(pages,1):
        mapped.append(dict(slide=i,role=p.get('role'),claim=p['claim'],sources=p['evidence'],seconds=p['seconds'],changes=p.get('changes',[]),uncertainty=p.get('uncertainty',[])))
    checks['mapping']=all(x['role'] and x['claim'] and x['sources'] and all(e.get('locator') and Path(e['source']).is_file() for e in x['sources']) for x in mapped)
    from template import audit
    from proof import review as inspect_pdf
    def screen(path):
        report=read(path)
        errors.extend(report.get('issues',[]))
        for i,page in enumerate(report['pages'],1):
            for k,flag in enumerate(page['review'],1):
                key=f'{path.stem}/{i}/{k}'
                note=r.get('resolutions',{}).get(key,{})
                if note.get('finding')!=flag or not str(note.get('reason') or '').strip():errors.append([key,flag])
    audit(plan,str(a),o/'deviations.json')
    screen(o/'deviations.json')
    checks['pdf']=False
    if b.is_file():
        try:
            verify(str(a))
            inspect_pdf(str(b),o/'typography.json')
            screen(o/'typography.json')
            with pdf.open(b) as doc:
                checks['pdf']=len(doc)==len(snap) and all(abs(p.rect.width-d.slide_width/12700)<2 and abs(p.rect.height-d.slide_height/12700)<2 for p in doc)
            if read(o/'render-check.json')['review'] and not r.get('review_resolution'):errors.append('inspect render-check.json')
        except Exception as ex:errors.append(str(ex))
    checks['reviewed']=all(r.get(k) is True for k in ('sources_checked','template_checked','visual_checked','scope_checked'))
    checks['version_match']=r.get('pptx_sha256')==digest(a) and b.is_file() and r.get('pdf_sha256')==digest(b)
    errors.extend(k for k,v in checks.items() if not v)
    obj=dict(case_id=c['case_id'],editable_source=a.name,export_artifact=b.name if b.is_file() else None,content_map=mapped,compliance_checks=checks,exceptions=errors)
    for k,v in r.get('additional_fields',{}).items():
        if k not in obj:obj[k]=v
    fields=c.get('output_contract',[])
    if isinstance(fields,dict):fields=fields.get('required',list(fields.get('properties',fields)))
    for field in fields:
        if isinstance(field,str) and field!='status' and field not in obj:errors.append('missing '+field)
    obj['status']='partial' if errors else 'success'
    write(o/'result.json',obj);write(o/'plan.json',j);write(o/'review.json',r)
    print(obj['status'],errors)
if __name__=='__main__':finish(*sys.argv[1:])