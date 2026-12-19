"""Read only; record numbers start at 1 after the header."""
import csv, sqlite3, hashlib, json, math
from pathlib import Path
from contextlib import closing
from datetime import date
from collections import Counter

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(c,root):
    p=(root/c['file']).resolve()
    if c.get('table'):
        with closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as db:
            table=c['table']
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                raise ValueError('unknown table')
            cur=db.execute('SELECT * FROM "' + table.replace('"','""')+'"')
            names=[i[0] for i in cur.description]
            data=cur.fetchall()
    else:
        with p.open(encoding='utf-8-sig',newline='') as f:
            rows=csv.reader(f,delimiter=c.get('delimiter',','))
            names=next(rows)
            data=list(rows)
    if len(set(names))!=len(names) or any(len(r)!=len(names) for r in data):
        raise ValueError('ambiguous headers or ragged rows')
    x,y=c['x'],c['y']
    g=c.get('group')
    if not {x,y,*([g] if g else [])}<=set(names):
        raise ValueError('check fields: '+repr(names))
    out=[]; rejects=[]; seen={}; dup=[]
    for i,row in enumerate(data,1):
        row=tuple(row)
        d=dict(zip(names,row))
        if row in seen: dup.append([seen[row],i])
        else: seen[row]=i
        def val(k):
            v=d[k]
            if v is None or str(v).strip() in ['',*c.get('missing',{}).get(k,[])]:
                raise ValueError('missing '+k)
            return str(v).strip()
        def number(k):
            z=float(val(k))
            if not math.isfinite(z): raise ValueError('nonfinite '+k)
            return z
        try:
            a=date.fromisoformat(val(x)).toordinal() if c.get('date') else number(x)
            b=number(y)
            label=val(g) if g else 'All'
        except ValueError as e:
            rejects.append(dict(record=i,raw=d,reason=str(e)));continue
        for axis,z in [('x',a),('y',b)]:
            if c.get(axis+'log') and z<=0: raise ValueError('nonpositive log '+axis+' record '+str(i))
        out.append(dict(record=i,raw=d,x=a,y=b,group=label))
    if not out: raise ValueError('no usable pairs')
    return out,dict(sha256=digest(p),fields=names,total=len(data),rejected=rejects,duplicates_retained=dup)

def load(c,root):
    rows,a=read(c,root)
    if c.get('mirror'):
        other,m=read({**c,'table':None,**c['mirror']},root)
        def counts(data):
            return Counter((r['group'],r['x'],r['y']) for r in data)
        if counts(rows)!=counts(other) or a['total']!=m['total']:
            raise ValueError('source mismatch: check types, version, repeated rows')
        a['mirror_selected_valid_pairs']=m
    return rows,a
