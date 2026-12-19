"""Synthetic interface + regression tests. No contest data."""
import sys,csv,json,sqlite3
from pathlib import Path
from contextlib import closing
from vector import render
from source import load

def test(d):
    d.mkdir(parents=True)
    data=[('A',1,4),('B',2,5),('A',3,6),('B',4,9),('A',1,4),('B',5,'ND')]
    with (d/'points.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f);w.writerow(['batch','time','signal']);w.writerows(data)
    with closing(sqlite3.connect(d/'s.db')) as db:
        db.execute('create table sample(batch text,time integer,signal real)')
        db.executemany('insert into sample values(?,?,?)',data[::-1]);db.commit()
    c=dict(case_id='demo',file='points.csv',mirror=dict(file='s.db',table='sample'),x='time',y='signal',
           xlabel='Time (s)',ylabel='Signal (mV)',title='Sensor response by batch',group='batch',missing={'signal':['ND']})
    p=d/'plan.json'
    def save(z):p.write_text(json.dumps(z),encoding='utf8')
    save(c)
    a=render(p,d/'svg')
    assert a['source']['duplicates_retained']==[[1,5]] and a['source']['rejected'][0]['record']==6
    assert len(a['marks'])==5 and a['marks'][0][1:]==a['marks'][4][1:]
    assert render(p,d/'repeat')['svg_sha256']==a['svg_sha256']
    for change in [dict(x='bad'),dict(table='bad',file='s.db'),dict(mode='trend'),dict(xlog=True),dict(title='long'*60)]:
        save({**c,**change})
        try:render(p,d/'unexpected')
        except ValueError:pass
        else:raise AssertionError(change)
    with closing(sqlite3.connect(d/'s.db')) as db:
        db.execute('update sample set signal=8 where time=4');db.commit()
    try:load(c,d)
    except ValueError as e:assert 'source mismatch' in str(e)
    else:raise AssertionError('missed changed value')
    with closing(sqlite3.connect(d/'s.db')) as db:
        db.execute('update sample set signal=9 where time=4');db.commit()
    save(c)
    print('PASS: 6 rows, 5 marks, 1 missing, 1 repeat, SVG replay identical, 6 rejection checks')
    if '--mpl' in sys.argv:
        from plot import draw
        draw(p,d/'mpl')
        print('PASS: matplotlib exports')
if __name__=='__main__':test(Path(sys.argv[1]))
