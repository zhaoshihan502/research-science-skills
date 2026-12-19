"""Synthetic reference and fault tests only. Python 3.9+."""
from clean import run,save,sha
from audit import verify
from pathlib import Path
import csv,json,sys,tempfile,copy
def demo(p):
    p.mkdir()
    lines=["id,metric,x,u"," a ,C,1.00,mg/L","B,C,0,mg/L","c,C,ND,mg/L","d,C,-999,mg/L","e,C,<0.05,mg/L","f,C,10001,mg/L","g,C,3,ppm","h,C,9,mg/L","i,C,2,mg/L","j,P,101,%","k,P,99,%","l,C,1.0000000000000000001,mg/L","m,C,not_a_number,mg/L","n,C,1e-3,g/L","z,Z,1,mg/L",",C,5,mg/L"]
    (p/"lab.csv").write_text("\n".join(lines),encoding="utf-8-sig")
    (p/"other.tsv").write_text("code\tmetric\tx\tu\nA\tC\t1000\tµg/L\nI\tC\t3\tmg/L",encoding="utf8")
    fields={"id":dict(type="text",normalize=["trim","casefold"],source="demo ID is case-insensitive"),
        "metric":dict(type="text",source="demo assay identifier"),
        "x":dict(type="number",by="metric",unit="u",source="demo value dictionary",
          missing={"ND":"not_detected","-999":"missing"},metrics={
            "C":dict(source="demo concentration",min="0",max="10000",warn_max="8",target="mg/L",
              units={"µg/L":["0.001","0"],"mg/L":["1","0"],"g/L":["1000","0"],"μg/mL":["1","0"]}),
            "P":dict(source="demo percent",min="0",max="100",units={"%":["1","0"]},target="%")})}
    cfg=dict(case_id="example",files=[dict(path="lab.csv"),dict(path="other.tsv",delimiter="\t",map={"code":"id"})],
        key=["id","metric"],duplicates="first_equivalent",fields=fields)
    save(p/"plan.json",cfg)
    def go(dest):return run(p,p/"plan.json",p/dest)
    q=go("out")
    assert q["actions"]=={"keep":14,"invalid_key":1,"duplicate":1,"conflict":2} and q["duplicate_groups"]==2
    with (p/"out/clean.csv").open(encoding="utf8",newline="") as f:
        data={r["id"]:r["x"] for r in csv.DictReader(f)}
    assert data==dict(a="1.00",b="0",c="",d="",e="",f="",g="",h="9",j="",k="99",l="1.0000000000000000001",m="",n="1.000",z="")
    assert q["output_profile"]["x"]["status"]==dict(ok=5,flag=1,missing=1,not_detected=1,censored=1,out_of_range=2,unknown_unit=1,invalid_number=1,unknown_metric=1)
    assert q==go("again")
    for name in ["quality.json","clean.csv","ledger.jsonl"]:
        assert sha(p/"out"/name)==sha(p/"again"/name)
    (p/"again/clean.csv").write_text("corrupt",encoding="utf8")
    try:verify(p/"again")
    except ValueError:pass
    else:raise AssertionError("tampering not caught")
    print("Synthetic reference passed:",q["input_rows"],q["output_rows"],q["actions"])
if __name__=="__main__":
    if len(sys.argv)>1:demo(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as d:demo(Path(d)/"demo")
