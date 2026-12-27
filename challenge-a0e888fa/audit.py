"""Read back saved files; no import from the cleaning implementation."""
from pathlib import Path
import sys,hashlib,csv,json
from decimal import Decimal
from collections import Counter
from fractions import Fraction
def check(test,label):
    if not test:raise ValueError("audit: "+str(label))
def verify(d):
    def read(p):return json.loads((d/p).read_text(encoding="utf8"))
    m=read("manifest.json");cfg=read("rules.json");q=read("quality.json")
    for name,digest in m["hashes"].items():
        check(hashlib.sha256((d/name).read_bytes()).hexdigest()==digest,name)
    with (d/"ledger.jsonl").open(encoding="utf8") as stream:
        rows=[json.loads(line) for line in stream]
    ids={r["id"]:r for r in rows}
    check(len(ids)==len(rows)==q["input_rows"],"input count")
    total=0
    for j,(spec,meta) in enumerate(zip(cfg["files"],m["inputs"]),1):
        with (d/meta["snapshot"]).open(encoding=spec.get("encoding","utf-8-sig"),newline="") as f:
            rr=csv.DictReader(f,delimiter=spec.get("delimiter",","))
            n=0
            for n,record in enumerate(rr,1):
                raw={spec.get("map",{}).get(k,k):v for k,v in record.items()}
                r=ids[str(j)+"."+str(n)]
                check(raw==r["raw"],"snapshot")
                for k,c in r["cells"].items():
                    check(raw[k]==c["raw"] and c["changed"]==(raw[k]!=c["value"] or c["unit_in"]!=c["unit_out"]),k)
            check(n==meta["rows"],"source count");total+=n
    check(total==len(rows),"balance")
    check(dict(Counter(r["action"] for r in rows))==q["actions"],"action count")
    with (d/"review.jsonl").open(encoding="utf8") as fh:
        for r in rows:
            for k,c in r["cells"].items():
                if c["changed"] or c["status"]!="ok" or r["action"]!="keep" or r["peer"]:
                    check(json.loads(next(fh))==dict(id=r["id"],field=k,action=r["action"],peer=r["peer"],**c),"review")
                p=c["proof"]
                if "operand" in p:
                    x,m,b=(Fraction(Decimal(str(p[t]))) for t in ("operand","scale","offset"))
                    check(x*m+b==Fraction(Decimal(c["value"])),"conversion "+r["id"])
        check(not fh.read(),"extra events")
    keys=Counter(tuple(r["key"]) for r in rows if all(r["key"]))
    check(sum(n>1 for n in keys.values())==q["duplicate_groups"],"groups")
    with (d/"clean.csv").open(encoding="utf8",newline="") as fh:clean=list(csv.DictReader(fh))
    kept=[r for r in rows if r["action"]=="keep"]
    check(len(clean)==len(kept)==q["output_rows"],"output count")
    check(len({tuple(r["key"]) for r in kept})==len(kept),"duplicate output")
    for item,r in zip(clean,kept):
        check(item["_row_id"]==r["id"],"id")
        for k,c in r["cells"].items():
            check(item[k]==c["value"],k)
            u=cfg["fields"][k].get("unit")
            if u:check(item[u]==(c["unit_out"] if item[k] else ""),"unit")
    for label,rs in [("input_profile",rows),("output_profile",kept)]:
        for k in cfg["fields"]:
            p=q[label][k];cells=[r["cells"][k] for r in rs]
            n=sum(not c["value"] for c in cells)
            check(p["blank"]==n and p["blank_fraction"]==(n/len(rs) if rs else None),k)
            check(p["status"]==dict(Counter(c["status"] for c in cells)),k)
            check(p["changed"]==sum(c["changed"] for c in cells),k)
            check(p["true_zero"]==sum(1 for c in cells if c["type"]=="number" and c["value"] and Decimal(c["value"]).is_zero()),k)
    buckets={}
    for label,rs in [("input",rows),("output",kept)]:
        for row in rs:
            for k,c in row["cells"].items():
                group=buckets.setdefault((k,c["metric"]),Counter())
                group.update([label,label+"_"+c["status"]])
                if label=="output" and c["value"] and c["unit_in"]!=c["unit_out"]:group.update(["unit_changed"])
    check({(r["field"],r["metric"]):r["counts"] for r in q["metrics"]}==buckets,"metric profile")
    return True
if __name__=="__main__":
    verify(Path(sys.argv[1]));print("snapshot, ledger, table and report agree")
