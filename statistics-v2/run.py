"""Run a declared statistical plan on CSV/TSV or one read-only SQLite table."""
import sys,platform,sqlite3,json,csv,hashlib,math,shutil,warnings
from pathlib import Path
from collections import Counter,defaultdict
from contextlib import closing
import scipy,numpy as np
from interpret import linear,brief
from stats_engine import analyze,describe,holm,require

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,data):
    p.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2,default=lambda v:v.item()),encoding="utf8")
def load(root,s):
    p=(root/s["file"]).resolve()
    require(root.resolve() in p.parents,"input outside root")
    meta=dict(file=s["file"],sha256=sha(p))
    if "table" in s:
        with closing(sqlite3.connect(p.as_uri()+"?mode=ro",uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            name=s["table"]
            require(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone(),"unknown table")
            table='"'+name.replace('"','""')+'"'
            sql="SELECT * FROM "+table
            cur=db.execute(sql)
            header=[c[0] for c in cur.description]
            rows=list(cur)
            meta.update(sql=sql,schema=list(db.execute("PRAGMA table_info("+table+")")))
    else:
        with p.open(encoding=s.get("encoding","utf-8-sig"),newline="") as stream:
            cur=csv.reader(stream,delimiter=s.get("delimiter",","),strict=True)
            header=next(cur,[]);rows=list(cur)
    cols=[s.get("map",{}).get(k,k) for k in header]
    require(cols and all(cols) and len(set(cols))==len(cols),"invalid headers")
    require(all(len(row)==len(cols) for row in rows),"malformed input")
    records=[dict(zip(cols,row)) for row in rows]
    meta.update(n=len(rows),columns=cols,storage={k:dict(Counter(type(r[k]).__name__ for r in records)) for k in cols})
    return records,meta

def compare(a,b,fields,numeric):
    from decimal import Decimal
    def key(r):
        def canon(k):
            v=r[k]
            if v is None:return ("null",)
            if k in numeric:
                try:
                    n=Decimal(str(v))
                    if n.is_finite():return ("num",n)
                except ArithmeticError:pass
            return ("raw",str(v))
        return tuple(canon(k) for k in fields)
    left,right=Counter(map(key,a)),Counter(map(key,b))
    return dict(fields=fields,only_primary=sum((left-right).values()),only_secondary=sum((right-left).values()))

def prepare(rows,j,c):
    mode=j["mode"];paired=mode in ("paired","spearman","pearson")
    variables=j["columns"]
    if mode=="paired":require(c["units"].get(variables[0])==c["units"].get(variables[1]),"convert paired measurements to common units")
    for opts in j.get("filter",{}).values():require(isinstance(opts,list) and opts and all(isinstance(x,str) for x in opts),"filter must be list of strings")
    if mode=="linear":
        paired=True
        require(2<=len(variables)<=32 and len(set(variables))==len(variables),"response then distinct predictors")
    require(mode=="linear" or len(variables)==(2 if paired else 1),"wrong number of numeric fields")
    for k in variables:require(c["units"].get(k),"confirm unit for "+k)
    if mode!="describe":require(j.get("basis") and j.get("independent_units") is True,"confirm design and independent sampling units")
    grouped=not paired and "group" in j
    require(not (paired and "group" in j),"use filter for stratified correlations or pairs")
    require(not (paired and len(set(variables))<2),"distinct columns required")
    levels=j["levels"] if grouped else ["all"]
    require(len(set(levels))==len(levels) and all(isinstance(a,str) for a in levels),"bad levels")
    groups={a:[] for a in levels};log=[];bins=defaultdict(list)
    for i,row in enumerate(rows,1):
        rec=dict(record=i,status="included",raw={k:row[k] if not isinstance(row[k],float) or math.isfinite(row[k]) else str(row[k]) for k in variables});log.append(rec)
        if any(str(row[k]) not in opts for k,opts in j.get("filter",{}).items()):
            rec["status"]="outside_target";continue
        raw=[row[k] for k in c.get("key",[])]
        if any(v is None or not str(v).strip() for v in raw):
            rec["status"]="missing_key";continue
        key=tuple(raw) if raw else (i,)
        bins[key].append(i)
    for key,ix in bins.items():
        if len(ix)>1:
            equal=all(rows[i-1]==rows[ix[0]-1] for i in ix)
            if not equal or c.get("dedup")!="exact_first":
                raise ValueError("unresolved repeated key at records "+str(ix))
            for i in ix[1:]:log[i-1].update(status="duplicate",kept=ix[0])
        i=ix[0];row=rows[i-1];rec=log[i-1]
        if grouped and (row[j["group"]] is None or not str(row[j["group"]]).strip() or str(row[j["group"]]) in c.get("missing",{}).get(j["group"],{})):
            rec.update(status="missing_group");continue
        label=str(row[j["group"]]) if grouped else "all"
        if label not in groups:rec.update(status="unmatched_group",group=label);continue
        values=[];issues={}
        for k in variables:
            v=row[k];s=str(v).strip()
            codes=c.get("missing",{}).get(k,{})
            if v is None or s=="" or s in codes:
                issues[k]=codes.get(s,"missing");continue
            try:num=float(s)
            except ValueError:issues[k]="invalid";continue
            if not math.isfinite(num):issues[k]="nonfinite";continue
            if k in c.get("bounds",{}):
                lo,hi=c["bounds"][k]
                if (lo is not None and num<lo) or (hi is not None and num>hi):
                    issues[k]="outside_declared_bounds";continue
            values.append(num)
        rec.update(group=label)
        if issues:rec.update(status="incomplete",issues=issues);continue
        groups[label].append((i,values));rec["values"]=values
    arrays=[];desc={}
    for label,pairs in groups.items():
        for index,k in enumerate(variables):
            a=np.array([v[index] for i,v in pairs],float)
            info=describe(a);info["iqr_records"]=[pairs[h][0] for h in info.pop("iqr_flags",[])]
            desc.setdefault(label,{})[k]=info;arrays.append(a)
    return arrays,dict(summary=desc,records=log,flow=dict(Counter(r["status"] for r in log)))

def run(plan,out):
    c=json.loads(plan.read_text(encoding="utf-8-sig"))
    out.mkdir(parents=True,exist_ok=False)
    alpha=c.get("alpha",.05);B=c.get("B",3000);seed=c.get("seed",2026)
    require(0<alpha<1 and B>=200,"invalid alpha or B")
    root=plan.parent
    report=dict(case_id=c["case_id"],alpha=alpha,B=B,seed=seed,plan_hash=sha(plan),
        versions=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,sqlite=sqlite3.sqlite_version),
        jobs=[],status="partial")
    for name in ["run.py","stats_engine.py","interpret.py","plot.py"]:
        src=Path(__file__).with_name(name);shutil.copyfile(src,out/name)
        report[name]=sha(src)
    shutil.copyfile(plan,out/"plan.json")
    def checkpoint():save(out/"report.json",report)
    checkpoint()
    try:
        rows,meta=load(root,c["input"]);report["input"]=meta
        require(rows,"empty input")
        counts=Counter(tuple(r.values()) for r in rows)
        report["identical_extra_rows"]=sum(n-1 for n in counts.values())
        require(c.get("key") or c.get("row_basis"),"supply key or explain why rows are distinct units")
        require(not report["identical_extra_rows"] or c.get("key") or c.get("duplicates_reason"),"decide whether repeated rows are replicates")
        if "mirror" in c:
            other,report["mirror"]=load(root,c["mirror"])
            mandatory=set(c.get("key",[]))
            for j in c["jobs"]:
                mandatory.update(j["columns"]);mandatory.update(j.get("filter",{}))
                if "group" in j:mandatory.add(j["group"])
            require(mandatory.issubset(c["compare"]) or c.get("mirror_scope_reason"),"mirror lacks analysis fields")
            diff=compare(rows,other,c["compare"],c.get("numeric",[]))
            report["difference"]=diff
            require(not (diff["only_primary"] or diff["only_secondary"]) or c.get("authority_reason"),"resolve source mismatch before analysis")
        require(c["jobs"],"no analyses")
    except Exception as e:
        report["error"]=str(e);checkpoint();return report
    families=defaultdict(list)
    for idx,j in enumerate(c["jobs"]):
        rec=dict(plan=j,status="partial");report["jobs"].append(rec)
        if j["mode"]!="describe":families[j.get("family","primary")].append(rec)
        with warnings.catch_warnings(record=True) as notes:
            warnings.simplefilter("always")
            try:
                arrays,info=prepare(rows,j,c)
                rec.update(info)
                require(sum(info["flow"].values())==len(rows),"row accounting")
                require(not info["flow"].get("unmatched_group") or j.get("scope_reason"),"unlisted group; declare levels or scope_reason")
                invalid=[r["record"] for r in info["records"] if any(v in ("invalid","nonfinite") for v in r.get("issues",{}).values())]
                require(not invalid or j.get("invalid_reason"),"review invalid values at "+str(invalid[:12]))
                require(all(len(a) for a in arrays),"empty analysis stratum")
                if j["mode"]!="describe":
                    rec["test"]=linear(arrays,j["columns"],alpha) if j["mode"]=="linear" else analyze(j,arrays,alpha,B,np.random.default_rng([seed,idx]))
                json.dumps(rec,allow_nan=False,default=lambda v:v.item())
                rec["status"]="computed"
            except Exception as e:
                rec.pop("test",None);rec["error"]=str(e)
                try:json.dumps(rec,allow_nan=False,default=lambda v:v.item())
                except Exception:rec.pop("summary",None)
            rec["warnings"]=[str(w.message) for w in notes]
        checkpoint()
    for items in families.values():
        adj=holm([r.get("test",{}).get("p",1.) for r in items])
        for rec,p in zip(items,adj):
            if "test" in rec:rec["test"]["family_holm_p"]=p
    if all(r["status"]=="computed" for r in report["jobs"]):report["status"]="computed"
    checkpoint()
    for idx,rec in enumerate(report["jobs"],1):
        if rec["status"]=="computed" and rec["plan"].get("plot"):
            try:
                from plot import plot
                name=f"diagnostic-{idx}.svg"
                plot(rec,c,out/name)
                rec["figure"]=name
            except Exception as exc:
                rec["plot_error"]=str(exc);report["status"]="partial"
    checkpoint()
    (out/"findings.md").write_text(brief(report,c),encoding="utf8")
    return report
if __name__=="__main__":
    result=run(*map(Path,sys.argv[1:]))
    print(result["status"],result.get("error",""))
    for rec in result["jobs"]:print(rec["plan"]["mode"],rec.get("flow"),rec.get("error",""))
    if result["status"]!="computed":sys.exit(2)
