"""Published aggregate table cleaning. Standard library, Python >=3.9."""
import csv,json,sys,hashlib,shutil,tempfile,platform,re,unicodedata
from pathlib import Path
from decimal import Decimal as D, localcontext,Inexact,InvalidOperation
from datetime import datetime,timezone
from collections import defaultdict,Counter
from audit import verify

def save(p,x):
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False),encoding="utf8")
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def number(s):
    t=str(s)
    if len(t)>150 or not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?",t):raise ValueError("invalid_number")
    x=D(t)
    if abs(x.as_tuple().exponent)>500:raise ValueError("invalid_exponent")
    return x
def norm(s,ops):
    for op in ops:
        if op=="trim":s=s.strip()
        elif op=="casefold":s=s.casefold()
        elif op=="nfkc":s=unicodedata.normalize("NFKC",s)
        elif op=="spaces":s=" ".join(s.split())
        elif op=="minus":s=s.replace("−","-")
        else:raise ValueError("unknown normalization "+op)
    return s

def parse(raw,f,metric,unit,unmapped=False):
    s=norm(raw,f.get("normalize",["trim"]))
    if unmapped:return "unknown_metric","",unit
    if not s or s in f.get("missing",{}):
        return f.get("missing",{}).get(s,"missing"),"",unit
    if s in f.get("aliases",{}):s=f["aliases"][s]
    if not s:return "unmapped","",unit
    typ=f["type"]
    if typ=="date":
        try:
            dt=datetime.strptime(s,f["format"])
            if dt.tzinfo:dt=dt.astimezone(timezone.utc)
            return "ok",dt.date().isoformat() if not re.search(r"%[HIMSfzX]",f["format"]) else dt.isoformat(),""
        except ValueError:return "bad_date","",""
    if typ=="text":
        if "allowed" in f and s not in f["allowed"]:return "unmapped","",""
        return "ok",s,""
    if typ!="number":raise ValueError("unsupported type")
    if re.match(r"^(?:[<>≤≥]|[Ll][Oo][Dd])",s):return "censored","",unit
    if f.get("decimal")==",":
        if "." in s:return "ambiguous_decimal","",unit
        s=s.replace(",",".")
    try:x=number(s)
    except (InvalidOperation,ValueError):return "invalid_number","",unit
    if "units" in f:
        if unit not in f["units"]:return "unknown_unit","",unit
        scale,offset=f["units"][unit]
        require(number(scale)!=0,"zero scale")
        with localcontext() as ctx:
            ctx.prec=2500;ctx.traps[Inexact]=True
            x=x*number(scale)+number(offset) if number(offset) else x*number(scale)
        unit=f["target"]
    if f.get("integer") and x!=x.to_integral_value():return "not_integer","",unit
    if ("min" in f and x<number(f["min"])) or ("max" in f and x>number(f["max"])):return "out_of_range","",unit
    warn=("warn_min" in f and x<number(f["warn_min"])) or ("warn_max" in f and x>number(f["warn_max"]))
    return ("flag" if warn else "ok"),str(x),unit

def resolve(raw,f,column,unknown):
    ops=f.get("unit_ops",["trim"])
    unit=norm(column,ops)
    inline=""
    conflict=False
    token=raw
    if f.get("inline_unit") and not unknown:
        # Split only complete, explicitly permitted suffixes. Preserve case.
        t=raw.strip()
        for suffix in sorted(f["units"],key=len,reverse=True):
            if not suffix or not t.endswith(suffix):continue
            prefix=t[:-len(suffix)].strip()
            v=norm(prefix,f.get("normalize",["trim"]))
            if not re.fullmatch(r"(?:<=|>=|[<>≤≥])?\s*[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[Ee][+-]?\d+)?",v):continue
            inline=suffix
            conflict=bool(unit and unit!=inline)
            unit=inline
            token=prefix
            break
    status,value,target=parse(token,f,"",unit,unknown)
    if conflict:status,value="unit_conflict",""
    proof=dict(inline=inline,unit_column=column,token=token)
    if value and "units" in f:
        proof["scale"],proof["offset"]=f["units"][unit]
        a=norm(token,f.get("normalize",["trim"]))
        a=f.get("aliases",{}).get(a,a)
        proof["operand"]=a.replace(",",".") if f.get("decimal")=="," else a
    return status,value,target,unit if inline else column,proof

def validate(f):
    legal=set("inline_unit type source normalize unit_ops missing aliases allowed format decimal integer units target min max warn_min warn_max by metrics unit".split())
    require(not set(f)-legal,"unrecognized field options "+str(set(f)-legal))
    require(f.get("type") in ("text","date","number"),"type")
    require(f.get("decimal",".") in (".",","),"decimal")
    require(all(isinstance(v,str) and v not in ("ok","flag","") for v in f.get("missing",{}).values()),"invalid missing category")
    if f["type"]=="date":require(f.get("format"),"date format")
    if f.get("by"):
        for metric,over in f["metrics"].items():
            require(not set(over)&{"unit","by","metrics"},"metric cannot change column layout")
            merged={**f,**over}
            del merged["by"],merged["metrics"]
            validate(merged)
        return
    if "inline_unit" in f:
        require(isinstance(f["inline_unit"],bool) and f.get("units"),"inline_unit needs units")
    if "units" in f or "unit" in f:
        require(f.get("unit") and f.get("units") and f.get("target") and f["type"]=="number","missing unit policy")
    for lo,hi in [("min","max"),("warn_min","warn_max")]:
        if lo in f and hi in f:require(number(f[lo])<=number(f[hi]),"inverted bounds")
def run(src,plan,out):
    def unique(pairs):
        require(len(dict(pairs))==len(pairs),"duplicate JSON key")
        return dict(pairs)
    cfg=json.loads(plan.read_text(encoding="utf-8-sig"),object_pairs_hook=unique,parse_float=str)
    fields=cfg["fields"];keys=cfg["key"];derived=set()
    require(keys and len(set(keys))==len(keys) and set(keys)<=set(fields),"invalid key")
    require(cfg.get("duplicates","review") in ["review","first_equivalent"],"unsupported duplicate policy")
    for name,f in fields.items():
        validate(f)
        require(f.get("source"),"cite field rule "+name)
        if f.get("by"):
            require(f["by"] in fields and f["by"]!=name and not fields[f["by"]].get("by"),"bad metric selector")
        if "unit" in f:
            require(f["unit"] not in derived,"shared unit column requires explicit adapter")
            derived.add(f["unit"])
    require(not derived.intersection(fields),"unit is a derived column")
    require(not out.exists(),"choose a fresh output directory")
    require(out.parent.is_dir(),"output parent missing")
    rows=[];groups=defaultdict(list);inputs=[]
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        dest=Path(tmp)/"result";dest.mkdir()
        shutil.copyfile(plan,dest/"rules.json")
        for j,spec in enumerate(cfg["files"],1):
            path=(src/spec["path"]).resolve()
            require(src.resolve() in path.parents,"source outside root")
            snap=dest/("input-"+str(j)+".bin")
            shutil.copyfile(path,snap)
            item=dict(path=spec["path"],snapshot=snap.name,sha256=sha(snap),rows=0)
            inputs.append(item)
            with snap.open(encoding=spec.get("encoding","utf-8-sig"),newline="") as fh:
                reader=csv.reader(fh,delimiter=spec.get("delimiter",","),strict=True)
                header=next(reader,[])
                require(header and len(header)==len(set(header)) and all(h.strip() for h in header),"missing or duplicate header")
                mapping=spec.get("map",{})
                require(set(mapping)<=set(header),"unknown mapped column")
                cols=[mapping.get(h,h) for h in header]
                require(len(set(cols))==len(cols) and set(cols)==set(fields)|derived,"schema mismatch "+repr(cols))
                for n,line in enumerate(reader,1):
                    require(len(line)==len(cols),"bad width record "+str(n))
                    raw=dict(zip(cols,line));cells={};rid=str(j)+"."+str(n)
                    for name in sorted(fields,key=lambda k:bool(fields[k].get("by"))):
                        f=fields[name];metric="";unknown=False
                        if f.get("by"):
                            metric=cells[f["by"]]["value"]
                            unknown=metric not in f["metrics"]
                            f={**f,**f["metrics"].get(metric,{})}
                        u=raw[f["unit"]] if "unit" in f else ""
                        status,value,target,u,proof=resolve(raw[name],f,u,unknown)
                        if status not in ("ok","flag"):target=""
                        cells[name]=dict(proof=proof,raw=raw[name],value=value,status=status,unit_in=u,unit_out=target,
                            type=f["type"],metric=metric,source=f["source"],changed=raw[name]!=value or u!=target)
                    key=tuple(str(D(cells[k]["value"]).as_integer_ratio()) if cells[k]["type"]=="number" and cells[k]["value"] else cells[k]["value"] for k in keys)
                    row=dict(id=rid,line_end=reader.line_num,raw=raw,cells=cells,key=key,action="keep",peer="")
                    rows.append(row);item["rows"]+=1
                    if not all(key) or any(cells[k]["status"] not in ("ok","flag") for k in keys):row["action"]="invalid_key"
                    else:groups[key].append(row)
        require(inputs,"no files")
        def fingerprint(r):
            return tuple((c["status"],c["unit_out"] if c["value"] else c["unit_in"],D(c["value"]) if c["type"]=="number" and c["value"] else c["value"] or c["raw"]) for c in r["cells"].values())
        for group in groups.values():
            if len(group)<2:continue
            equal=len({fingerprint(r) for r in group})==1
            for i,r in enumerate(group):
                r["peer"]=group[0]["id"]
                if not equal:r["action"]="conflict"
                elif cfg.get("duplicates")=="first_equivalent":r["action"]="duplicate" if i else "keep"
                else:r["action"]="review_duplicate"
        names=list(fields)+sorted(derived)
        require("_row_id" not in names,"reserved name")
        with (dest/"clean.csv").open("w",encoding="utf8",newline="") as fo,(dest/"ledger.jsonl").open("w",encoding="utf8") as log:
            writer=csv.DictWriter(fo,fieldnames=["_row_id"]+names)
            writer.writeheader()
            for r in rows:
                log.write(json.dumps(r,ensure_ascii=False)+"\n")
                if r["action"]!="keep":continue
                values={k:c["value"] for k,c in r["cells"].items()}
                for k,f in fields.items():
                    if "unit" in f:values[f["unit"]]=r["cells"][k]["unit_out"] if values[k] else ""
                writer.writerow(dict(values,_row_id=r["id"]))
        with (dest/"review.jsonl").open("w",encoding="utf8") as fh:
            for r in rows:
                for k,c in r["cells"].items():
                    if c["changed"] or c["status"]!="ok" or r["action"]!="keep" or r["peer"]:
                        event=dict(id=r["id"],field=k,action=r["action"],peer=r["peer"],**c)
                        fh.write(json.dumps(event,ensure_ascii=False)+"\n")
        def profile(rs):
            result={}
            for k in fields:
                count=Counter(r["cells"][k]["status"] for r in rs)
                blank=sum(not r["cells"][k]["value"] for r in rs)
                result[k]=dict(status=count,blank=blank,blank_fraction=blank/len(rs) if rs else None,
                    true_zero=sum(1 for r in rs if r["cells"][k]["type"]=="number" and r["cells"][k]["value"] and D(r["cells"][k]["value"])==0),
                    changed=sum(r["cells"][k]["changed"] for r in rs))
            return result
        kept=[r for r in rows if r["action"]=="keep"]
        report=dict(case_id=cfg["case_id"],input_rows=len(rows),output_rows=len(kept),
            actions=Counter(r["action"] for r in rows),duplicate_groups=sum(len(g)>1 for g in groups.values()),
            input_profile=profile(rows),output_profile=profile(kept),empty_files=[i["path"] for i in inputs if not i["rows"]])
        detail=defaultdict(Counter)
        for r in rows:
            for k,c in r["cells"].items():
                record=detail[(k,c["metric"])]
                record["input"]+=1
                record["input_"+c["status"]]+=1
                if r["action"]=="keep":
                    record["output"]+=1
                    record["output_"+c["status"]]+=1
                    if c["value"] and c["unit_in"]!=c["unit_out"]:record["unit_changed"]+=1
        report["metrics"]=[dict(field=k,metric=m,counts=v) for (k,m),v in sorted(detail.items())]
        save(dest/"quality.json",report)
        replay=json.loads((dest/"rules.json").read_text(encoding="utf-8-sig"),parse_float=str)
        for spec,item in zip(replay["files"],inputs):spec["path"]=item["snapshot"]
        (dest/"replay.json").write_text(json.dumps(replay,ensure_ascii=False,indent=2),encoding="utf8")
        for script in ["clean.py","audit.py"]:shutil.copyfile(Path(__file__).with_name(script),dest/script)
        save(dest/"manifest.json",dict(inputs=inputs,python=platform.python_version(),randomness="none",
            hashes={p.name:sha(p) for p in dest.iterdir()}))
        verify(dest)
        dest.rename(out)
    return report

if __name__=="__main__":
    report=run(*map(Path,sys.argv[1:]))
    print(report["input_rows"],report["output_rows"],dict(report["actions"]))
