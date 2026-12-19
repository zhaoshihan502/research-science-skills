"""Inspect and selectively patch a trusted SVG. Select by stable preorder number."""
from series import *
import csv
E.register_namespace('','http://www.w3.org/2000/svg')
E.register_namespace('xlink','http://www.w3.org/1999/xlink')
def refine(p,rules=None,d=None):
    raw=p.read_bytes()
    check(b'<!ENTITY' not in raw,'entity declarations not supported')
    root=E.fromstring(raw)
    nodes=list(root.iter())
    tags=[e.tag.split('}')[-1] for e in nodes]
    for e,t in zip(nodes,tags):
        check(t not in ['script','foreignObject'] and not any(k.lower().startswith('on') for k in e.attrib),'active content')
    if rules is None:
        print(json.dumps(dict(sha256=sha(raw),elements=[dict(index=i,tag=t,attr={k:v[:180] for k,v in e.attrib.items()},text=e.text) for i,(e,t) in enumerate(zip(nodes,tags))]),ensure_ascii=False))
        return
    c=json.loads(rules.read_bytes())
    check(c['sha256']==sha(raw),'wrong input version')
    terms={}
    if c.get('terms'):
        with (rules.parent/c['terms']).open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                a,b=r[c['from']],r[c['to']]
                check(a and b and terms.get(a,b)==b,'ambiguous term')
                terms[a]=b
    log=[];seen=set()
    for job in c['changes']:
        i=job['index'];e=nodes[i]
        check(i>=0 and i not in seen and tags[i]==job['tag'],'ambiguous target')
        seen.add(i)
        before=dict(e.attrib)
        old=e.text
        if 'token' in job:
            token=c['tokens'][job['token']]
            for k,v in token.items():
                check(k in ['fill','stroke','stroke-width','font-size','font-family','font-weight','stroke-linecap','stroke-linejoin'],'geometry locked')
                check(k not in e.get('style','') and not e.get('class'),'resolve CSS before changing presentation attributes')
                if k in ['fill','stroke'] and v!='none':color(v)
                e.set(k,str(v))
        if 'term' in job:
            check(tags[i] in ['text','tspan'] and old==job['term'] and old in terms,'not an exact authorized term')
            e.text=terms[old]
        log.append(dict(index=i,before=before,after=e.attrib,old=old,new=e.text))
    d.mkdir(parents=True)
    dest=d/p.name;E.ElementTree(root).write(dest,encoding='utf-8')
    check(E.tostring(E.parse(dest).getroot())==E.tostring(root),'roundtrip mismatch')
    put(d/'changes.json',dict(source=sha(raw),output=sha(dest.read_bytes()),changes=log,tokens=c['tokens']))
    if '--svg-only' not in sys.argv:png(dest,d/(p.stem+'.png'),2)
if __name__=='__main__':
    refine(Path(sys.argv[1])) if len(sys.argv)==2 else refine(*map(Path,sys.argv[1:4]))
