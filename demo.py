"""Synthetic regression and recovery example."""
import csv,json,sqlite3,sys
from pathlib import Path
from contextlib import closing
from flow import run,encode

def demo(d):
    d.mkdir(parents=True)
    rows=[(str(i),g,x) for i,(g,x) in enumerate(zip('AAAAABBBBB',['1','2','3','4','50','2','3','4','5','6']))]
    rows+=[rows[0],('10','A','ND'),('11','B','-1'),('12','A','bad')]
    with (d/'data.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['id','batch','score']);w.writerows(rows)
    with closing(sqlite3.connect(d/'data.db')) as db:
        db.execute('create table samples(code text, class text, value text)')
        db.executemany('insert into samples values(?,?,?)',rows[::-1]);db.commit()
    c=dict(case_id='example',file='data.csv',fields=dict(id='id',group='batch',value='score'),
           mirror=dict(file='data.db',table='samples',fields=dict(id='code',group='class',value='value')),
           duplicates='exact_first',missing=dict(value=['ND']),bounds=[0,100],basis='Synthetic batches, unique sample ID',
           unit='mg',measure='Mass',levels=['A','B'])
    p=d/'plan.json';out=d/'run'
    def go():
        p.write_bytes(encode(c));return run(p,out)
    def reused():return [i['reused'] for i in json.loads((out/'status.json').read_bytes())['log']]
    def fail(stage):
        try:go()
        except ValueError:
            r=json.loads((out/'status.json').read_bytes())
            assert r['state']=='failed' and r['stage']==stage
        else:raise AssertionError(stage)
    s=go()
    a=s['groups']['A']
    assert (a['mean'],a['median'],a['mean_without_flags'],a['flagged_retained'])==(12,3,2.5,[5])
    assert s['groups']['B']['mean']==4
    assert json.loads((out/'clean.json').read_bytes())['flow']==dict(included=10,duplicate=1,missing_value=1,outside_dictionary=1,invalid_number=1)
    assert go()==s and reused()==[True]*3
    (out/'clean.json').write_text('{}')
    assert go()==s and reused()==[True,False,True]
    c['measure']='x'*70;fail('render')
    c['measure']='Mass';assert go()==s and reused()==[True]*3
    c['factor']=.001;c['unit']='g'
    assert go()['groups']['A']['median']==.003 and reused()==[True,False,False]
    c['factor']=1;c['unit']='mg'
    c['mirror']['table']='absent';fail('raw')
    c['mirror']['table']='samples'
    with closing(sqlite3.connect(d/'data.db')) as db:
        db.execute("update samples set value='17' where code='3'");db.commit()
    fail('clean')
    with closing(sqlite3.connect(d/'data.db')) as db:
        db.execute("update samples set value='4' where code='3'");db.commit()
    assert go()==s
    if '--welch' in sys.argv:
        c.update(method='welch',independent=True,assumptions='Synthetic arithmetic check only, skew makes inference unreliable')
        t=go()['test']['comparisons'][0]
        assert t['difference']==8 and t['family_ci'][0]<0<t['family_ci'][1]
        print('Welch example',t)
    print('PASS: 14 -> 10, audit, IQR, replay, cache corruption, render recovery, rescaling, missing table, mirror mismatch')
if __name__=='__main__':demo(Path(sys.argv[1]))
