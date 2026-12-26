"""Synthetic only. Optionally pass old flow directory as second argument."""
import csv,json,sqlite3,sys,subprocess,math
from contextlib import closing
from pathlib import Path
from flow import encode
from panel import panel

d=Path(sys.argv[1]).resolve()
d.mkdir(parents=True)
db=d/'mirror.db'
p=d/'plan.json'
read=lambda f:json.loads(f.read_bytes())
rows=[('A',1,10),('A',2,20),('A',2,20),('A',4,40),('B',5,30),('B',6,20),('B',7,10),('B','ND',0),('B',8,'bad')]
c=dict(case_id='toy',basis='Synthetic units; one row per observation',
 source=dict(file='a.csv',group='g',columns=dict(X='x',Y='y')),
 mirror=dict(file='mirror.db',table='obs',group='g',columns=dict(X='x',Y='y')),
 metrics=dict(X=dict(unit='cm',missing=['ND']),Y=dict(unit='g')),pairs=[['X','Y']])
def setup(data):
    with (d/'a.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['g','x','y']);w.writerows(data)
    with closing(sqlite3.connect(db)) as con:
        con.execute('drop table if exists obs')
        con.execute('create table obs(g text,x,y)')
        con.executemany('insert into obs values(?,?,?)',data[::-1]);con.commit()
def go(tag,status='verified',err=''):
    p.write_bytes(encode(c))
    try:panel(p,d/tag)
    except Exception as e:
        if status!='failed' or err not in str(e):raise
    s=read(d/tag/'panel_status.json')
    assert s['status']==status,s
    print(tag,status,err)
    if status!='failed':return read(d/tag/'summary.json')
setup(rows)
a=go('gold')
assert [a['metrics'][k]['groups']['B']['n'] for k in ['X','Y']]==[4,4]
assert a['pairs'][0]['records']==list(range(1,8))
assert [round(z['spearman'],8) for z in a['pairs'][1:]]==[1,-1]
assert read(d/'gold/panel_status.json')['repeated_projections']==1
assert go('repeat')==a
with closing(sqlite3.connect(db)) as con:
    con.execute("update obs set y=50-y where g='A' and x in (1,4)");con.commit()
def contrast(old):
    for k in ('x','y'):
        plan=dict(case_id='toy',basis=c['basis'],measure=k,unit='cm' if k=='x' else 'g',file='a.csv',
            fields=dict(group='g',value=k),mirror=dict(file='mirror.db',table='obs'),missing=dict(value=['ND']))
        q=d/(k+'.json');q.write_bytes(encode(plan))
        subprocess.run([sys.executable,'-B',str(old/'flow.py'),str(q),str(d/('single_'+k))],check=True)
    print('single-column checks both accepted swapped pairs')
contrast(Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).parent)
go('swap','failed','joint mismatch')
assert len(read(d/'swap/differences.json'))==4
setup(rows)
with closing(sqlite3.connect(db)) as con:
    con.execute("update obs set y='other' where y='bad'");con.commit()
go('token','failed','joint mismatch')
setup(rows[:2])
go('small','partial')
setup([('A',1,'ND')]*5)
go('absent','partial')
setup([])
go('empty','failed','empty')
setup(rows)
c['mirror']['table']='unknown'
go('wrong','failed','unknown table')
c['mirror']['table']='obs'
for n in (150,178,1030):
    setup([(str(i%3),i,3*i+1) for i in range(n)])
    a=go('size'+str(n))
    assert a['pairs'][0]['n']==n and math.isclose(a['pairs'][0]['pearson'],1)
from analysis_steps import summarize
try:summarize({'rows':[dict(group=str(i%2),value=i,record=i,reason=None) for i in range(10)]},dict(method='welch',independent='false',assumptions='unsafe'))
except ValueError as e:assert 'independent' in str(e)
else:raise AssertionError('invalid boolean')
print('PASS strict boolean')
