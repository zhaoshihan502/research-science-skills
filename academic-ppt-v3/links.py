"""Audit evidence at its declared location, and preserved material in actual slides."""
from deck import *
from revise import snapshot

def excerpt(e):
    path=Path(e['source'])
    if path.suffix.lower()=='.json':
        obj=read(path)
        ptr=e.get('pointer','')
        if not ptr.startswith('/'):raise ValueError('JSON evidence needs /pointer')
        for field in ptr[1:].split('/'):
            k=field.replace('~1','/').replace('~0','~')
            if isinstance(obj,list) and k.isdecimal():obj=obj[int(k)]
            elif isinstance(obj,dict):obj=obj[k]
            else:raise ValueError('invalid pointer '+ptr)
        if isinstance(obj,(list,dict)):raise ValueError('point to one JSON value')
        return str(obj) if obj is not None else ''
    if path.suffix.lower()=='.pptx':
        pages=snapshot(Presentation(str(path)))
        if not 1<=e['page']<=len(pages):raise ValueError('slide number')
        slide=pages[e['page']-1]
        if e.get('shape_id')=='notes':return slide['notes']
        return contents(slide['objects'][str(e['shape_id'])])
    if path.suffix.lower()=='.pdf':
        with pdf.open(path) as book:
            if not 1<=e['page']<=len(book):raise ValueError('page')
            return book[e['page']-1].get_text()
    if path.suffix.lower() in ['.txt','.md','.csv','.tsv']:
        return path.read_text(encoding='utf-8-sig')
    return ''

def contents(x):
    return '\n'.join(map(str,[x['text'],*x.get('cells',[]),*x.get('categories',[]),*x.get('series',[])]))

def audit_links(c,d,o):
    slides=snapshot(d)
    required=c.get('required_sources',{})
    used={k:[] for k in required}
    problems=[];routes=[];mapped=set()
    origin=c.get('starting_deck')
    old=snapshot(Presentation(origin)) if origin else []
    for i,(p,s) in enumerate(zip(c['pages'],slides),1):
        for e in p['evidence']:
            k=e.get('source_id')
            if not k:continue
            try:
                if Path(required[k]).resolve()!=Path(e['source']).resolve():raise ValueError('source mismatch')
                if not norm(e['quote']) or norm(e['quote']) not in norm(excerpt(e)):raise ValueError('quote absent')
                if not e['locator'].strip():raise ValueError('locator missing')
                used[k].append(i)
            except Exception as ex:problems.append([i,k,str(ex)])
        for route in p.get('from_slides',[]):
            n=route['slide']
            if not 1<=n<=len(old):problems.append([i,'invalid origin',n]);continue
            mapped.add(n)
            routes.append(dict(before=n,after=i,reason=route.get('reason'),layout=s['layout']))
            if not route.get('reason'):problems.append([i,'migration reason'])
            if route.get('keep_notes') and old[n-1]['notes']!=s['notes']:problems.append([i,'notes changed',n])
            for key in route.get('keep_ids',[]):
                x=old[n-1]['objects'].get(str(key))
                def retained(y):
                    return x and any(x.get(a) for a in ('text','cells','image','series')) and all(x.get(a)==y.get(a) for a in ('text','cells','image','series','categories'))
                if not any(retained(y) for y in s['objects'].values()):problems.append([i,'lost content',n,key])
    for k,v in used.items():
        if not v:problems.append(['uncovered source',k])
    skipped=c.get('omit_slides',{})
    for n in range(1,len(old)+1):
        if n not in mapped and not skipped.get(str(n)):problems.append(['unmapped slide',n])
        if n in mapped and str(n) in skipped:problems.append(['contradictory omission',n])
    write(o/'coverage.json',dict(source_pages=used,routes=routes,omissions=skipped,issues=problems))
    return problems
