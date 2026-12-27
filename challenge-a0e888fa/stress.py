"""Additional synthetic fixtures including failure paths."""
from clean import run,save,sha
from pathlib import Path
import json, tempfile,csv
with tempfile.TemporaryDirectory() as t:
    root=Path(t);p=root/"in.csv";rules=root/"rules.json"
    cfg=dict(files=[dict(path="in.csv",delimiter=";",encoding="gb18030")],key=["样本","时间"],case_id="stress",duplicates="first_equivalent",
        fields={"样本":dict(type="text",source="test ID"),"时间":dict(type="date",format="%Y-%m-%d %H:%M%z",source="test timestamp"),
        "测量":dict(type="number",decimal=",",source="test assay",unit="单位",target="mg/L",units={"μg/mL":["1","0"]})})
    header="样本;时间;测量;单位\n"
    def trial(tag,txt,fail=False):
        save(rules,cfg)
        p.write_bytes(txt if isinstance(txt,bytes) else txt.encode("gb18030"))
        before=sha(p);dest=root/tag
        try:q=run(root,rules,dest)
        except (ValueError,UnicodeError,csv.Error,FileNotFoundError):
            assert fail and not dest.exists() and sha(p)==before,tag
            return
        assert not fail and sha(p)==before,tag
        return q
    q=trial("tz",header+"001;2024-01-01 08:00+0800;1,50;μg/mL\n001;2024-01-01 00:00+0000;1,5;μg/mL\n002;2023-02-29 08:00+0800;2;μg/mL")
    assert q["actions"]==dict(keep=1,invalid_key=1,duplicate=1)
    with (root/"tz/clean.csv").open(encoding="utf8",newline="") as f:
        row=next(csv.DictReader(f))
        assert [row[k] for k in ["样本","时间","测量","单位"]]==["001","2024-01-01T00:00:00+00:00","1.50","mg/L"],row
    assert trial("empty",header)["input_profile"]["测量"]["blank_fraction"] is None
    assert trial("allblank",header+"001;2024-01-01 00:00+0000;;μg/mL")["output_profile"]["测量"]["blank_fraction"]==1
    for tag,s in [("zero",""),("width",header+"001;bad"),("badquote",header+'"bad'),("encoding",b"\xff"),("header","样本;时间;时间;单位\n")]:trial(tag,s,True)
    cfg["fields"]["测量"]["normalize"]=["trim","minus"]
    neg=trial("minus",header+"007;2024-01-01 08:00+0800;−1,50;μg/mL")
    assert "-1.50" in (root/"minus/clean.csv").read_text(encoding="utf8")
    invalid=trial("invalid",header+"008;2024-01-01 08:00+0800;ND;μg/mL")
    assert all(not m["counts"].get("unit_changed") for m in invalid["metrics"])
    cfg["fields"]["测量"]["min"]="10";cfg["fields"]["测量"]["max"]="2"
    trial("inverted",header,True)
    print("GB18030, timezone, date, precision, zero padding, empty, all missing and rollback checks passed")
