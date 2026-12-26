"""Synthetic smoke test; run in an empty scratch folder only."""
from deck import *
if Path('base.pptx').exists():raise FileExistsError('use empty directory')
Presentation().save('base.pptx')
Path('example.txt').write_text('Synthetic pilot. Table 1. Median wait: A 14 min, B 10 min. No random assignment.',encoding='utf8')
p=dict(role='finding',layout=1,seconds=35,claim='Group B had a shorter median wait',
 notes='Read the medians from left to right. Assignment was not random, so we cannot infer a treatment effect. Next, consider confounding.',
 evidence=[dict(source='example.txt',locator='Table 1',quote='A 14 min, B 10 min',kind='observation',limits='nonrandomized')],
 blocks=[dict(ph=0,text='Group B had a shorter median wait',pt=30),dict(ph=1,text='A   14 min\nB   10 min\nNonrandomized pilot (Table 1)',pt=22)])
c=dict(case_id='synthetic',base='base.pptx',mode='new',count=1,seconds=45,pages=[p],changes=['Summarized medians without causal claims'])
write('plan.json',c)
build('plan.json','demo')
assert not read('demo/version.json')['issues']
c.update(base='demo/presentation.pptx',mode='edit')
p['blocks'][0]['text']='Median wait differed by four minutes'
p['claim']=p['blocks'][0]['text']
p['evidence'][0]['quote']='A 18 min'
p['seconds']=55
write('fault.json',c);build('fault.json','fault')
assert len(read('fault/version.json')['issues'])>=2
assert Presentation('fault/presentation.pptx').slides[0].shapes.title.text==p['claim']