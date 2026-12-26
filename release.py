"""Run against agent-authored checklist derived from the ORIGINAL output_contract."""
import sys,json,hashlib,math
from pathlib import Path

def read(p):
    def unique(items):
        d=dict(items)
        if len(d)!=len(items):raise ValueError('duplicate JSON key')
        return d
    def finite(s):
        x=float(s)
        if not math.isfinite(x):raise ValueError('nonfinite JSON')
        return x
    return json.loads(p.read_text(encoding='utf-8-sig'),object_pairs_hook=unique,parse_float=finite,parse_constant=finite)

def at(x,path):
    for key in path:x=x[key]
    return x

def check(case,folder,rules):
    answer=read(folder/'result.json')
    if answer['case_id']!=case['case_id']:raise ValueError('case_id')
    types={'string':(str,),'array':(list,),'object':(dict,),'boolean':(bool,),'integer':(int,),'number':(int,float),'null':(type(None),)}
    def local(name):
        path=(folder/name).resolve()
        if Path(name).is_absolute() or folder.resolve() not in path.parents or not path.is_file() or not path.stat().st_size:raise ValueError(name)
        return path
    if not rules['fields']:raise ValueError('empty checklist')
    for f in rules['fields']:
        v=at(answer,f['path'])
        if type(v) not in types[f['type']] or ('enum' in f and v not in f['enum']):raise ValueError(f)
        if f.get('artifact'):local(v)
        if 'from' in f:
            file,path=f['from'];expected=at(read(local(file)),path)
            if 'atol' in f:
                if not math.isclose(v,expected,rel_tol=0,abs_tol=f['atol']):raise ValueError(f)
            elif v!=expected:raise ValueError(f)
    for name in rules.get('files',[]):local(name)
    for sub in rules.get('panels',[]):
        p=local(str(Path(sub)/'panel_status.json'))
        s=read(p)
        if s['case_id']!=case['case_id'] or s['status'] not in ('verified','partial'):raise ValueError(sub)
        if s['status']=='partial' and not rules.get('allow_partial'):raise ValueError('review partial')
        for name,h in s['files'].items():
            if hashlib.sha256(local(str(Path(sub)/name)).read_bytes()).hexdigest()!=h:raise ValueError(name)
    print('PASS declared checklist only:',len(rules['fields']))
if __name__=='__main__':check(read(Path(sys.argv[1])),Path(sys.argv[2]),read(Path(sys.argv[3])))
