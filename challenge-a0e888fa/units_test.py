"""Synthetic acceptance test. Optional argument points to a local 1.1 script."""
import json,sys,subprocess,tempfile
from pathlib import Path
from clean import run
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    (root/"data.csv").write_text("""id,v,u
01,1200 ug/L,
02,0 mg/L,mg/L
03,1.2 mg/L,ug/L
04,<2 ug/L,
05,-999 mg/L,
06,3 nmol/L,
07,1.1e2 ug/L,
08,1200,ug/L
08,1.2 mg/L,
09,1.2 mg/L,
09,1.3 mg/L,
10,2 mg/L,
11,5 mg/L,
""",encoding="utf8")
    spec=dict(type="number",source="synthetic dictionary B",unit="u",units={"mg/L":["1","0"],"ug/L":["0.001","0"]},target="mg/L",missing={"-999":"missing"},warn_max="1.5",max="4")
    cfg=dict(case_id="unit-demo",files=[dict(path="data.csv")],key=["id"],duplicates="first_equivalent",fields=dict(id=dict(type="text",source="synthetic dictionary A"),v=spec))
    plan=root/"plan.json"
    def save():plan.write_text(json.dumps(cfg),encoding="utf8")
    def rows(folder):return [json.loads(x) for x in (folder/"ledger.jsonl").read_text(encoding="utf8").splitlines()]
    def evaluate(folder):
        records=rows(folder)
        correct=["ok","ok","unit_conflict","censored","missing","invalid_number","ok","ok","ok","ok","ok","flag","out_of_range"]
        hits=sum(r["cells"]["v"]["status"]==a for r,a in zip(records,correct))
        print(folder.name,hits,"/13 status matches")
        return records,hits
    if len(sys.argv)>1:
        save()
        subprocess.run([sys.executable,"-B",sys.argv[1],root,plan,root/"old"],check=True)
        evaluate(root/"old")
    spec["inline_unit"]=True
    save()
    dest=root/"new"
    q=run(root,plan,dest)
    data,hits=evaluate(dest)
    assert hits==13 and q["actions"]=={"keep":10,"duplicate":1,"conflict":2}
    assert [r["cells"]["v"]["value"] for r in data[:7]]==["1.200","0","","","","","0.11"]
    run(dest,dest/"replay.json",root/"again")
    for name in ["clean.csv","ledger.jsonl","review.jsonl","quality.json"]:
        assert (dest/name).read_bytes()==(root/"again"/name).read_bytes()
    print("Values, actions and four replay files verified")
