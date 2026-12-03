"""Frozen-policy historical replay on RE1-OB and previously unused RE1-SS."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import pandas as pd
from scripts.run_benchmark import REPO, download
from src.full_benchmark import REVISION, split_cases
from src.incidents import FIT_ROWS,CAL_ROWS,QUANTILE,QUIET_SECONDS,WINDOW_SECONDS,replay,evaluate_incidents


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,default=Path("data/raw/rcaeval"))
    p.add_argument("--output",type=Path,default=Path("data/processed/e2e"))
    p.add_argument("--offline",action="store_true")
    args=p.parse_args()
    root=args.cache/REVISION
    args.output.mkdir(parents=True,exist_ok=True)

    def obtain(relative):
        path=root/relative
        if not path.exists():
            if args.offline:
                raise FileNotFoundError(path)
            download(f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{relative}",path)
        return path,hashlib.sha256(path.read_bytes()).hexdigest()

    index,index_hash=obtain("cases.parquet")
    all_cases=pd.read_parquet(index)
    ob=split_cases(all_cases)
    ss=all_cases[all_cases.dataset.eq("RE1-SS")].copy()
    ss["split"]="external"
    if len(ss)!=125 or not ss.case.is_unique:
        raise ValueError("Expected 125 unique RE1-SS cases")
    cases=pd.concat([ob,ss[ob.columns]],ignore_index=True)
    cases.to_csv(args.output/"cases.csv",index=False)

    def process(row):
        if not re.fullmatch(r"re1(?:ob|ss)_[a-zA-Z0-9-]+_(cpu|mem|disk|delay|loss)_[1-5]",row.case):
            raise ValueError("Unexpected case name")
        path,digest=obtain(f"{row.case}/metrics.parquet")
        ip,ih=obtain(f"{row.case}/inject_time.txt")
        frame=pd.read_parquet(path)
        if len(frame)!=row.n_timesteps or frame.shape[1]-1!=row.n_metrics:
            raise ValueError("Index mismatch")
        incidents,_,_,baseline_end=replay(frame)
        # Only after predictions are finished read labels.
        onset=int(ip.read_text().strip())
        if onset!=row.inject_time:
            raise ValueError("Injection index mismatch")
        records=evaluate_incidents(incidents,onset,row.root_cause_service,baseline_end)
        meta={"case":row.case,"dataset":row.dataset,"split":row.split,"fault":row.fault,"truth":row.root_cause_service}
        return [{**meta,**x,"ranking":json.dumps(x["ranking"])} for x in records],{
            **meta,"metrics_sha256":digest,"inject_sha256":ih,"rows":len(frame)}

    records,manifest,errors=[],[],[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs=[(row,pool.submit(process,row)) for row in cases.itertuples(index=False)]
        for row,job in jobs:
            try:
                result,info=job.result()
                records.extend(result)
                manifest.append(info)
                print(f"OK {row.dataset} {row.case}",flush=True)
            except Exception as exc:
                errors.append({"case":row.case,"error":str(exc)})
                print(f"ERROR {row.case}: {exc}",flush=True)
    (args.output/"errors.json").write_text(json.dumps(errors,indent=2),encoding="utf-8")
    pd.DataFrame(manifest).to_csv(args.output/"provenance.csv",index=False)
    if errors or len(manifest)!=250:
        raise RuntimeError(f"Incomplete E2E benchmark: {len(manifest)}/250")
    df=pd.DataFrame(records)
    if len(df)!=500 or df.duplicated(["case","method"]).any():
        raise RuntimeError("Incomplete method coverage")
    df.to_csv(args.output/"case-results.csv",index=False)
    group=df.groupby(["dataset","split","method"])
    metrics=["detected","any_false_episode","false_episodes","top1","top3","top5","rr",
             "calibration_overlap","detection_delay_seconds","diagnosis_delay_seconds"]
    summary=group[metrics].mean().reset_index().rename(columns={"rr":"mrr"})
    summary["cases"]=group.size().to_numpy()
    summary["detected_cases"]=group.detected.sum().to_numpy()
    summary["ranked_cases"]=group.diagnosis_delay_seconds.count().to_numpy()
    summary.to_csv(args.output/"summary.csv",index=False)
    meta={"revision":REVISION,"index_sha256":index_hash,"cases":250,
          "loaded_rows":sum(m["rows"] for m in manifest),"fit_rows":FIT_ROWS,"calibration_rows":CAL_ROWS,
          "quantile":QUANTILE,"quiet_seconds":QUIET_SECONDS,"window_seconds":WINDOW_SECONDS,
          "mode":"historical replay; first new post-injection episode; no oracle onset in detector"}
    (args.output/"metadata.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    (args.output/"environment.txt").write_text(subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True),encoding="utf-8")
    print("E2E_METADATA",json.dumps(meta),flush=True)
    print("E2E_SUMMARY",summary.to_json(orient="records"),flush=True)


if __name__=="__main__":
    main()
