"""Execute locked external protocol; rerun offline to verify deterministic outputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import pandas as pd
from scripts.run_benchmark import REPO,download
from src.full_benchmark import REVISION
from src.research_eval import METHODS,evaluate,aggregate,paired_bootstrap,failures

COHORTS={"RE2-TT":90,"RE3-SS":30}
EXPOSED={"RE1-OB","RE1-SS","RE1-TT","RE2-OB","RE2-SS"}


def cohort(index):
    selected=index[index.dataset.isin(COHORTS)].sort_values(["dataset","case"]).copy()
    if selected.dataset.value_counts().to_dict()!=COHORTS or not selected.case.is_unique:
        raise ValueError("Unexpected cohort counts")
    if not selected[["time_start","time_end"]].notna().all().all():
        raise ValueError("Missing metadata intervals")
    prior=index[index.dataset.isin(EXPOSED)]
    if len(prior)!=555:
        raise ValueError("Unexpected exposed cohort counts")
    if not prior[["time_start","time_end"]].notna().all().all():
        raise ValueError("Missing exposed intervals")
    overlap=[]
    for row in selected.itertuples():
        other=prior[prior.system.eq(row.system)]
        overlap.append(bool(((other.time_start<=row.time_end)&(other.time_end>=row.time_start)).any()))
    selected["prior_overlap"]=overlap
    return selected


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--offline",action="store_true")
    p.add_argument("--output",type=Path,default=Path("data/processed/phase7"))
    args=p.parse_args()
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    lock=json.loads(Path("experiments/phase7_protocol.json").read_text())
    assert lock["revision"]==REVISION and lock["cohorts"]==COHORTS and lock["methods"]==list(METHODS)
    old=json.loads(Path("experiments/fusion_policy_lock.json").read_text())
    assert all(p=={"threshold":8,"persistence":5} for p in old["policies"].values())
    root=Path("data/raw/rcaeval")/REVISION
    def obtain(relative):
        path=root/relative
        if not path.exists():
            if args.offline:
                raise FileNotFoundError(path)
            download(f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{relative}",path)
        return path,hashlib.sha256(path.read_bytes()).hexdigest()
    ip,ih=obtain("cases.parquet")
    selected=cohort(pd.read_parquet(ip))
    selected.to_csv(out/"cohort.csv",index=False)
    eligible=selected[~selected.prior_overlap]
    def process(row):
        prefix=row.dataset.lower().replace("-","")
        if not re.fullmatch(prefix+r"_[a-zA-Z0-9-]+_[a-zA-Z0-9]+_[1-6]",row.case):
            raise ValueError("Unexpected case path")
        path,h=obtain(f"{row.case}/metrics.parquet")
        frame=pd.read_parquet(path)
        if len(frame)!=row.n_timesteps or frame.shape[1]-1!=row.n_metrics:
            raise ValueError("Index mismatch")
        onset_path,oh=obtain(f"{row.case}/inject_time.txt")
        onset=int(onset_path.read_text().strip())
        if onset!=row.inject_time:
            raise ValueError("Injection mismatch")
        meta={"case":row.case,"dataset":row.dataset,"root":row.root_cause_service,"fault":row.fault}
        result=evaluate(frame,onset,row.root_cause_service)
        return [{**meta,"method":m,**result[m]} for m in METHODS],{**meta,"rows":len(frame),"metric_sha256":h,"inject_sha256":oh}
    records,manifest,errors=[],[],[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs=[(row,pool.submit(process,row)) for row in eligible.itertuples(index=False)]
        for row,job in jobs:
            try:
                a,b=job.result()
                records.extend(a)
                manifest.append(b)
                print("OK",row.case,flush=True)
            except Exception as exc:
                errors.append({"case":row.case,"error":str(exc)})
                print("ERROR",row.case,str(exc),flush=True)
    (out/"errors.json").write_text(json.dumps(errors,indent=2))
    pd.DataFrame(manifest).to_csv(out/"provenance.csv",index=False)
    if errors or len(manifest)!=len(eligible) or len(records)!=len(eligible)*len(METHODS):
        raise RuntimeError("Incomplete benchmark; no partial summary")
    df=pd.DataFrame(records).sort_values(["dataset","case","method"])
    if df.duplicated(["case","method"]).any():
        raise RuntimeError("Duplicate paired results")
    df.to_csv(out/"case-results.csv",index=False)
    payload={"metadata":{"revision":REVISION,"index_sha256":ih,"planned":COHORTS,
                         "evaluated":eligible.dataset.value_counts().to_dict(),
                         "quarantined":selected[selected.prior_overlap].case.tolist(),
                         "rows":sum(x["rows"] for x in manifest),"case_method_records":len(df)},
             "summary":aggregate(df),"contrasts":paired_bootstrap(df),"failures":failures(df)}
    (out/"summary.json").write_text(json.dumps(payload,indent=2,allow_nan=False))
    (out/"environment.txt").write_text(subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True))
    for key in ("metadata","summary","contrasts","failures"):
        print("PHASE7_"+key.upper(),json.dumps(payload[key],allow_nan=False),flush=True)


if __name__=="__main__":
    main()
