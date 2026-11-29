"""Offline computational replay of a completed benchmark archive.

Run with benchmark.py checked out at the exact archived git commit.
Never changes the original results. No network access.
"""
import json
from pathlib import Path
import benchmark as b

def main():
    r=b.R
    c=b.read("commitment.json")
    if c["config"]["code_sha256"]!=b.h(b.__file__):raise ValueError("Benchmark code differs from archived version")
    for name,key in [("targets.json","target_sha256"),("labels.json","label_sha256"),("sources.json","source_sha256")]:
        if b.h(r/name)!=c[key]:raise ValueError("Reference hash mismatch: "+name)
    for k,v in b.read("sources.json").items():
        if isinstance(v,dict) and "sha256" in v:
            p=b.RAW/(v["sha256"]+".dat")
            if not p.exists() or b.h(p)!=v["sha256"]:raise ValueError("Source evidence missing or changed: "+k)
    pred=b.read("predictions.json")
    if b.h(r/"predictions.json")!=b.read("prediction_commitment.json")["sha256"]:raise ValueError("Prediction digest mismatch")
    targets={x["id"]:x for x in b.read("targets.json")}
    labels=b.read("labels.json")
    if len(pred)!=len(targets) or {x["id"] for x in pred}!=set(targets):raise ValueError("Incomplete predictions")
    original_request=b.request
    original_sleep=b.time.sleep
    mismatches=[];replayed=0;unreplayable=[]
    try:
        b.time.sleep=lambda _:None
        for x in pred:
            digest=x.get("sha256")
            if not digest:
                unreplayable.append(dict(id=x["id"],reason="No successful raw response"))
                continue
            raw=b.RAW/(digest+".dat")
            if b.h(raw)!=digest:raise ValueError("Photometric evidence mismatch "+x["id"])
            b.request=lambda *args,**kwargs:raw.read_bytes()
            y=b.collect(targets[x["id"]])
            replayed+=1
            if y.get("status")!=x.get("status") or y.get("metrics")!=x.get("metrics"):mismatches.append(x["id"])
    finally:
        b.request=original_request
        b.time.sleep=original_sleep
    report=dict(replayed=replayed,total=len(pred),mismatches=mismatches,unreplayable=unreplayable,metrics=b.evaluate(pred,labels),scope="Same-code offline replay; not independent algorithm or external review")
    Path("reproduction.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps(report,indent=2))
    return int(bool(mismatches) or not replayed)
if __name__=="__main__":raise SystemExit(main())
