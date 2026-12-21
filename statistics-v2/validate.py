"""Run from the skill directory with an optional path to another implementation."""
import sys,tempfile,copy,json,subprocess
from pathlib import Path
def compare_runs(base,d):
    subprocess.run([sys.executable,'-B',str(base/'demo.py'),str(d)],check=True)
    cfg=json.loads((d/'plan.json').read_text())
    failures=[]
    for label in ('unit','scope','filter','mirror','missing_code'):
        c=copy.deepcopy(cfg)
        j=next(a for a in c['jobs'] if a['mode']==('paired' if label=='unit' else 'welch'))
        c['jobs']=[j]
        if label=='unit':c['units']['pre']='percent'
        if label=='scope':j['levels']=['A','B']
        if label=='filter':j['filter']={'group':'ABC'}
        if label=='mirror':c['compare']=['id']
        if label=='missing_code':c['missing']['score']={}
        plan=d/'trial.json';plan.write_text(json.dumps(c))
        subprocess.run([sys.executable,'-B',str(base/'run.py'),str(plan),str(d/label)],capture_output=True,check=False)
        r=json.loads((d/label/'report.json').read_text())
        print(label,r['status'],r.get('error') or r['jobs'][0].get('error'))
        if r['status']!='partial':failures.append(label)
    assert not failures,failures
    from xml.etree import ElementTree as ET
    from run import run,save
    j=next(x for x in cfg["jobs"] if x["mode"]=="paired")
    j.update(mode="linear",plot=True)
    cfg["jobs"]=[cfg["jobs"][0],j];cfg["jobs"][0]["plot"]=True
    save(plan,cfg)
    r=run(plan,d/"graphics")
    assert r["status"]=="computed"
    for rec in r["jobs"]:
        root=ET.parse(d/"graphics"/rec["figure"])
        assert len(root.findall(".//{*}circle"))==rec["flow"]["included"]==15
    print("plots and data accounting passed")
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:compare_runs(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent,Path(tmp)/'test')