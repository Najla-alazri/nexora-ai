"""Development-only diagnostics and locked RE2-OB metrics-only evaluation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import pandas as pd
from scripts.run_benchmark import REPO,download
from src.full_benchmark import REVISION,split_cases
from src.incidents_v3 import METHODS,GRID,Policy,prepare,replay,assess,select,diagnostic


def cohort(index,stage):
    if stage=="development":
        cases=split_cases(index)
        return cases[cases.split.eq("development")].copy()
    cases=index[index.dataset.eq("RE2-OB")].copy()
    cases["split"]="holdout"
    previous=index[index.dataset.eq("RE1-OB")]
    if len(cases)!=90 or not cases.case.is_unique:
        raise ValueError("Expected 90 unique RE2-OB cases")
    # Fail closed on overlapping time ranges from previously exposed same-system recordings.
    for row in cases.itertuples():
        if ((previous.time_start<=row.time_end)&(previous.time_end>=row.time_start)).any():
            raise ValueError("Overlapping RE1-OB and RE2-OB recording intervals")
    return cases


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=["development","holdout"],required=True)
    p.add_argument("--cache",type=Path,default=Path("data/raw/rcaeval"))
    p.add_argument("--output",type=Path,default=Path("data/processed/v3"))
    p.add_argument("--offline",action="store_true")
    args=p.parse_args()
    root=args.cache/REVISION
    out=args.output/args.stage
    out.mkdir(parents=True,exist_ok=True)

    def obtain(relative):
        path=root/relative
        if not path.exists():
            if args.offline:
                raise FileNotFoundError(path)
            download(f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{relative}",path)
        return path,hashlib.sha256(path.read_bytes()).hexdigest()

    lock=None
    if args.stage=="holdout":
        lock=json.loads(Path("experiments/v3_policy_lock.json").read_text(encoding="utf-8"))
        if lock["revision"]!=REVISION or lock["development_cases"]!=75 or lock["holdout"]!="RE2-OB":
            raise ValueError("Invalid lock")
        policies={m:[Policy(**lock["policies"][m])] for m in METHODS}
    else:
        policies={m:[Policy(*x) for x in GRID] for m in METHODS}
    ip,index_hash=obtain("cases.parquet")
    cases=cohort(pd.read_parquet(ip),args.stage)
    expected=75 if args.stage=="development" else 90
    if len(cases)!=expected or not cases.case.is_unique:
        raise ValueError("Unexpected cohort")
    cases.to_csv(out/"cases.csv",index=False)

    def process(row):
        prefix="re1ob" if args.stage=="development" else "re2ob"
        if not re.fullmatch(prefix+r"_[a-zA-Z0-9-]+_(cpu|mem|disk|delay|loss|socket)_[1-5]",row.case):
            raise ValueError("Unexpected case path")
        path,digest=obtain(f"{row.case}/metrics.parquet")
        frame=pd.read_parquet(path)
        if len(frame)!=row.n_timesteps or frame.shape[1]-1!=row.n_metrics:
            raise ValueError("Index mismatch")
        prepared=prepare(frame)
        predictions=[(m,p,replay(prepared,m,p)) for m in METHODS for p in policies[m]]
        onset_path,ih=obtain(f"{row.case}/inject_time.txt")
        onset=int(onset_path.read_text().strip())
        if onset!=row.inject_time:
            raise ValueError("Injection mismatch")
        meta={"case":row.case,"dataset":row.dataset,"split":row.split,"fault":row.fault}
        records=[{**meta,"method":m,**asdict(p),**assess(result,onset,row.root_cause_service,prepared[1],p.threshold)}
                 for m,p,result in predictions]
        diag={**meta,**diagnostic(frame,onset)} if args.stage=="development" else None
        return records,diag,{**meta,"rows":len(frame),"metric_sha256":digest,"inject_sha256":ih}

    records,diags,manifest,errors=[],[],[],[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs=[(row,pool.submit(process,row)) for row in cases.itertuples(index=False)]
        for row,job in jobs:
            try:
                a,b,c=job.result()
                records.extend(a)
                if b is not None:
                    diags.append(b)
                manifest.append(c)
                print("OK",row.case,flush=True)
            except Exception as exc:
                errors.append({"case":row.case,"error":str(exc)})
                print("ERROR",row.case,str(exc),flush=True)
    (out/"errors.json").write_text(json.dumps(errors,indent=2),encoding="utf-8")
    pd.DataFrame(manifest).to_csv(out/"provenance.csv",index=False)
    candidates=sum(map(len,policies.values()))
    if errors or len(manifest)!=expected or len(records)!=expected*candidates:
        raise RuntimeError("Incomplete benchmark")
    df=pd.DataFrame(records)
    df.to_csv(out/"candidate-results.csv",index=False)
    if args.stage=="development":
        chosen,grid=select(df)
        grid.to_csv(out/"grid.csv",index=False)
        diag=pd.DataFrame(diags)
        diag.to_csv(out/"baseline-diagnostics.csv",index=False)
        diag_summary=diag[["eligible_metrics","near_constant_fraction","drift_fraction","monotone_fraction"]].mean().to_dict()
        print("V3_DIAGNOSTIC",json.dumps(diag_summary),flush=True)
        lock={"revision":REVISION,"development_cases":75,"holdout":"RE2-OB","holdout_cases":90,
              "policies":chosen,"objective":"top1 + detected - any_false_episode - raw_fpr"}
        (out/"policy.json").write_text(json.dumps(lock,indent=2),encoding="utf-8")
        print("V3_LOCK",json.dumps(lock),flush=True)
        df=pd.concat([df[df.method.eq(m)&df.threshold.eq(p["threshold"])&df.persistence.eq(p["persistence"])]
                      for m,p in chosen.items()],ignore_index=True)
    if len(df)!=expected*len(METHODS) or df.duplicated(["case","method"]).any():
        raise RuntimeError("Incomplete selected rows")
    df.to_csv(out/"case-results.csv",index=False)
    cols=["detected","any_false_episode","false_episodes","raw_fpr","raw_recall","coverage",
          "root_service_detected","ranked","top1","top3","mrr","delay_seconds","calibration_overlap"]
    summary=df.groupby("method")[cols].mean().reset_index()
    summary["cases"]=expected
    summary.to_csv(out/"summary.csv",index=False)
    meta={"stage":args.stage,"dataset":str(cases.dataset.iloc[0]),"cases":expected,
          "loaded_rows":sum(x["rows"] for x in manifest),"revision":REVISION,"index_sha256":index_hash,
          "policies":lock["policies"],"candidates":candidates}
    (out/"metadata.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    (out/"environment.txt").write_text(subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True),encoding="utf-8")
    print("V3_METADATA",json.dumps(meta),flush=True)
    print("V3_SUMMARY",summary.to_json(orient="records"),flush=True)


if __name__=="__main__":
    main()
