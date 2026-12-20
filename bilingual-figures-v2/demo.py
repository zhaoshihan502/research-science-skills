"""Synthetic labels, independent version selection, and failure tests."""
from labels import *
def demo(d,zh,en):
    d.mkdir(parents=True)
    svg=d/'input.svg'
    svg.write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="240" viewBox="0 0 840 240">
<rect width="840" height="240" fill="#FFFFFF"/>
<rect x="20" y="20" width="340" height="200" rx="18" fill="#E6F4F0"/>
<rect x="480" y="20" width="340" height="200" rx="18" fill="#EAF0F9"/>
<path d="M372 120 H468" stroke="#304E70" stroke-width="4"/>
<path d="M468 120 L453 111 V129Z" fill="#304E70"/>
<text id="left" x="90" y="122" font-size="22">Concentraion</text>
<text id="right" x="548" y="122" font-size="22">CO2 presure</text></svg>''',encoding='utf8')
    with (d/'terms.csv').open('w',encoding='utf8',newline='') as f:
        csv.writer(f).writerows([['id','old','zh','en'],['left','Concentraion','样品中的钠离子浓度','Sodium ion concentration (Na⁺, μg/mL)'],['right','CO2 presure','二氧化碳分压','Partial pressure of CO₂ (kPa)']])
    jobs=[]
    for i,(k,old) in enumerate([('left','Concentraion'),('right','CO2 presure')]):
        b=[34+i*460,32,346+i*460,208]
        jobs.append(dict(id=k,old=old,object='panel '+k,font=zh,fonts={'en':en},preferred=24,minimum=18,
                        erase=b,boxes=[b],color='#183959',locks={'en':['(Na⁺, μg/mL)' if not i else 'CO₂ (kPa)']}))
    c=dict(case_id='synthetic',source=svg.name,sha256=sha(svg.read_bytes()),count=2,table='terms.csv',
           labels=jobs,protected=[[366,98,476,139]])
    def go(k):
        p=d/(k+'.json');write(p,c);run(p,d/k)
    for langs in [['en'],['zh'],['zh','en']]:
        c['languages']=langs;go('-'.join(langs))
    pic=d/'input.png';render(ET.parse(svg).getroot()).save(pic)
    c.update(source=pic.name,sha256=sha(pic.read_bytes()))
    clean=ET.parse(svg).getroot()
    for e in clean.findall('{'+NS+'}text'):clean.remove(e)
    render(clean).save(d/'blank.png');c['clean_plate']='blank.png';go('raster')
    def reject(name):
        try:go(name)
        except ValueError as e:print(name,'rejected:',e);return
        raise AssertionError(name)
    c['count']=1;reject('wrong_count');c['count']=2
    jobs[0]['boxes']=[[35,40,55,55]];reject('overflow')
    jobs[0]['boxes']=jobs[1]['boxes'];reject('overlap')
    jobs[0]['erase']=[350,105,400,155];reject('arrow')
    c['sha256']='invalid';reject('wrong_source')
if __name__=='__main__':demo(Path(sys.argv[1]),*sys.argv[2:4])
