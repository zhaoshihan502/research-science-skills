"""Synthetic symbols only. Run in a fresh folder."""
from series import *
def demo(d):
    d.mkdir(parents=True)
    assets={}
    for k,shape in [('sample','<circle cx="30" cy="30" r="27" fill="#207977"/><circle cx="30" cy="30" r="13" fill="#D6F2E9"/>'),
                    ('sensor','<rect x="3" y="3" width="54" height="54" rx="8" fill="#314D79"/><path d="M10 32H20L26 17L34 45L40 32H50" stroke="#FFFFFF" stroke-width="3" fill="none"/>')]:
        p=d/(k+'.svg')
        p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 60">'+shape+'</svg>',encoding='utf8')
        assets[k]=dict(role=k,file=p.name,source='synthetic demo')
    style=dict(revision='1',background='#FFFFFF',assets=assets,
        lines=dict(flow=dict(color='#3E546B',width=2,head='arrow',length=10)),
        text=dict(body=dict(font='Helvetica',weight='normal',size=15,color='#162D45')))
    def fig(name,vertical):
        nodes=[];labels=[]
        for i,k in enumerate(['sample','sensor']):
            x,y=(42,16+i*144) if vertical else (32+i*178,20)
            nodes.append(dict(id=k,role=k,asset=k,box=[x,y,60,60]))
            labels.append(dict(style='body',text=k.title(),at=[x+30,y+83]))
        edge={'from':'sample','to':'sensor','kind':'flow','points':[[72,76],[110,76],[110,132],[72,132],[72,160]] if vertical else [[92,50],[210,50]]}
        return dict(id=name,orientation='TB' if vertical else 'LR',size=[150,264] if vertical else [302,124],
                    nodes=nodes,labels=labels,edges=[edge],count=2,required={'sample':1,'sensor':1})
    c=dict(case_id='synthetic',style=style,figures=[fig('panelA',False),fig('panelB',True)])
    p=d/'plan.json';p.write_bytes(blob(c));run(p,d/'first')
    q=d/'first'/'replay.json';v=json.loads(q.read_bytes())
    v['figures'][1]=fig('panelB',False);v['figures'].append(fig('panelC',True))
    q=q.with_name('expanded.json');q.write_bytes(blob(v));run(q,d/'second')
    for ext in ['svg','png']:
        assert (d/'first'/('panelA.'+ext)).read_bytes()==(d/'second'/('panelA.'+ext)).read_bytes()
    bad=[dict(count=3),dict(orientation='RL'),dict(required={'sample':2})]
    bank={k:asset(d,a) for k,a in assets.items()}
    for diff in bad:
        try:build({**c['figures'][0],**diff},style,bank)
        except ValueError:continue
        raise AssertionError(diff)
    print('PASS add, replace, unchanged SVG and PNG, reject count/orientation/mapping drift')
if __name__=='__main__':demo(Path(sys.argv[1]))
