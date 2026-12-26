from revise import *
from copy import deepcopy
import example
job=read('plan.json')
p=deepcopy(job['pages'][0])
Path('values.csv').write_text('Group,Median\nA,14\nB,10\n')
p.update(role='comparison',claim='Observed waits by group',notes='Point out the two group medians. A randomized follow-up would test whether assignment explains the difference.')
p['blocks']=[dict(ph=0,text=p['claim']),dict(ph=1,chart='column',csv='values.csv',category='Group',series=['Median'],unit='Wait (min)',format='0')]
p['evidence'].append(dict(source='values.csv',quote='A,14',locator='rows 2-3'))
job['pages'][0]['role']='finding'
job['pages'][0]['bindings']=[dict(source=x,display=x) for x in ['A 14 min','B 10 min']]
job.update(count=2,seconds=90,pages=job['pages']+[p])
write('two.json',job);build('two.json','pair')
src='pair/presentation.pptx'
d=Presentation(src)
assert list(d.slides[1].shapes[-1].chart.series[0].values)==[14,10]
op=dict(page=1,id=d.slides[0].shapes.title.shape_id,old='Group B had a shorter median wait',new='Median wait was lower in B',reason='shorten without causal language')
write('patch.json',dict(sha256=digest(src),edits=[op]))
patch(src,'patch.json','v2.pptx')
assert [r['changed'] for r in read('v2.pptx.diff.json')['pages']]==[True,False]
try:patch('v2.pptx','patch.json','bad.pptx')
except ValueError as e:assert str(e)=='stale base'
else:raise AssertionError
print(read('v2.pptx.log.json'))