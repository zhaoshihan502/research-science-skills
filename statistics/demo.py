"""Generate a synthetic CSV and reordered SQLite snapshot. No contest answers."""
from pathlib import Path
import csv,json,sqlite3,sys,math,tempfile,copy
from contextlib import closing
from run import run,save,compare
from stats_engine import holm

def demo(d):
    d.mkdir()
    rows=[]
    for g,vals in zip("ABC",[[1,2,3,4,5],[2,3,4,5,6],[3,4,5,6,7]]):
        for i,x in enumerate(vals):
            rows.append([g+str(i),g,x,x-[0,1,2,1,1][i]])
    rows+=[rows[0],["C5","C","ND",2]]
    with (d/"data.csv").open("w",newline="",encoding="utf8") as f:
        w=csv.writer(f);w.writerow(["id","group","score","pre"]);w.writerows(rows)
    with closing(sqlite3.connect(d/"test.db")) as db:
        db.execute('CREATE TABLE sample(id TEXT, "group" TEXT, score REAL, pre REAL)')
        db.executemany("INSERT INTO sample VALUES(?,?,?,?)",rows[::-1]);db.commit()
    def job(m):
        j=dict(mode=m,basis="synthetic independent IDs; aligned measurements by row",independent_units=True,columns=["score"])
        if m in ("paired","spearman","pearson"):j["columns"].append("pre")
        else:j.update(group="group",levels=list("ABC"))
        return j
    jobs=[job(k) for k in ("anova","welch","rank","paired","pearson","spearman")]
    c=dict(case_id="synthetic",key=["id"],dedup="exact_first",units={"score":"points","pre":"points"},
        missing={"score":{"ND":"not_detected"}},input={"file":"data.csv"},mirror={"file":"test.db","table":"sample"},
        compare=["id","group","score","pre"],numeric=["score","pre"],seed=23,B=400,jobs=jobs)
    save(d/"plan.json",c)
    r=run(d/"plan.json",d/"out")
    assert r["status"]=="computed",str([i.get("error") for i in r["jobs"]])
    a,w,k,p,cor,s=[x["test"] for x in r["jobs"]]
    assert r["jobs"][0]["flow"]==dict(included=15,duplicate=1,incomplete=1)
    assert not sum(r["difference"][i] for i in ["only_primary","only_secondary"])
    assert math.isclose(a["F"],2) and math.isclose(a["p"],.75**6) and math.isclose(a["eta2_descriptive"],.25)
    assert math.isclose(w["F"],24/13) and math.isclose(w["df2"],8)
    assert math.isclose(p["estimate"],1) and p["df"]==14 and math.isclose(p["t"],math.sqrt(35))
    # Centered sums of squares 40 and 34, cross product 34.
    import statistics
    assert math.isclose(cor["r"],34/math.sqrt(40*34))
    assert math.isclose(cor["r"],statistics.correlation([i[2] for i in rows[:15]],[i[3] for i in rows[:15]]))
    assert math.isclose(k["comparisons"][0]["cliffs_delta"],-.36)
    assert holm([.03,.002,.04])==[.06,.006,.06]
    assert run(d/"plan.json",d/"repeat")==r
    for name in ("constant","wrong_table","unconfirmed","collision","no_units","empty_group","one"):
        z=copy.deepcopy(c);j=job("welch");z["jobs"]=[j]
        if name=="constant":
            j.update(mode="paired",columns=["pre","pre"]);j.pop("group");j.pop("levels")
        if name=="wrong_table":z["mirror"]["table"]="absent"
        if name=="unconfirmed":j["independent_units"]=False
        if name=="collision":z["key"]=["group"]
        if name=="no_units":z["units"]={}
        if name=="empty_group":j["levels"].append("D")
        if name=="one":j["filter"]={"id":["A0","B0","C0"]}
        save(d/"bad.json",z)
        assert run(d/"bad.json",d/name)["status"]=="partial",name
    print("Synthetic tests passed: 6 analyses, reproducible replay, 7 failure paths")
    print("F",a["F"],"p",a["p"],"eta2",a["eta2_descriptive"],"paired t",p["t"])

if __name__=="__main__":
    if len(sys.argv)>1:demo(Path(sys.argv[1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:demo(Path(tmp)/"practice")
