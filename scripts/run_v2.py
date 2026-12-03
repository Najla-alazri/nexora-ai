"""Development-only policy selection or frozen RE1-TT evaluation, never both."""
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
from scripts.run_benchmark import REPO, download
from src.full_benchmark import REVISION, split_cases
from src.incidents import replay as replay_v1
from src.incidents_v2 import GRID, Policy, prepare, replay, assess, select_policy


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=["development","holdout"],required=True)
    p.add_argument("--cache",type=Path,default=Path("data/raw/rcaeval"))
    p.add_argument("--output",type=Path,default=Path("data/processed/v2"))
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

    # Holdout requires an immutable, checked-in development lock before any TT telemetry.
    lock=None
    if args.stage=="holdout":
        lock=json.loads(Path("experiments/v2_policy_lock.json").read_text(encoding="utf-8"))
        if lock["revision"]!=REVISION or lock["development_cases"]!=75:
            raise ValueError("Invalid policy lock")
        policies=[Policy(**lock["policy"])]
    else:
        policies=[Policy(*x) for x in GRID]
    index,index_hash=obtain("cases.parquet")
    all_cases=pd.read_parquet(index)
    if args.stage=="development":
        cases=split_cases(all_cases)
        cases=cases[cases.split.eq("development")]
        expected,prefix=75,"re1ob"
    else:
        cases=all_cases[all_cases.dataset.eq("RE1-TT")].copy()
        cases["split"]="holdout"
        expected,prefix=125,"re1tt"
    if len(cases)!=expected or not cases.case.is_unique:
        raise ValueError("Unexpected cohort coverage")
    cases.to_csv(out/"cases.csv",index=False)

    def process(row):
        if not re.fullmatch(prefix+r"_[a-zA-Z0-9-]+_(cpu|mem|disk|delay|loss)_[1-5]",row.case):
            raise ValueError("Unexpected case name")
        path,digest=obtain(f"{row.case}/metrics.parquet")
        frame=pd.read_parquet(path)
        if len(frame)!=row.n_timesteps or frame.shape[1]-1!=row.n_metrics:
            raise ValueError("Index mismatch")
        # Predictions before label loading. Reuse identical fit across candidates.
        v1,score,threshold,baseline=replay_v1(frame)
        v1_hit=score.gt(threshold).where(score.notna())
        prep=prepare(frame)
        predicted=[]
        for policy in policies:
            incidents,_,sig,end=replay(frame,policy,prep)
            predicted.append((policy,incidents,sig.hit,end))
        ip,ih=obtain(f"{row.case}/inject_time.txt")
        onset=int(ip.read_text().strip())
        if onset!=row.inject_time:
            raise ValueError("Injection index mismatch")
        meta={"case":row.case,"dataset":row.dataset,"split":row.split,"fault":row.fault}
        baseline_rows=[{**meta,"version":"V1",**x} for x in assess(v1,v1_hit,onset,row.root_cause_service,baseline)]
        rows=[]
        for policy,incidents,hit,end in predicted:
            rows.extend({**meta,"version":"V2",**asdict(policy),**x}
                        for x in assess(incidents,hit,onset,row.root_cause_service,end))
        return baseline_rows,rows,{**meta,"rows":len(frame),"metric_sha256":digest,"inject_sha256":ih}

    baseline,records,manifest,errors=[],[],[],[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs=[(row,pool.submit(process,row)) for row in cases.itertuples(index=False)]
        for row,job in jobs:
            try:
                a,b,c=job.result()
                baseline.extend(a)
                records.extend(b)
                manifest.append(c)
                print("OK",row.case,flush=True)
            except Exception as exc:
                errors.append({"case":row.case,"error":str(exc)})
                print("ERROR",row.case,str(exc),flush=True)
    (out/"errors.json").write_text(json.dumps(errors,indent=2),encoding="utf-8")
    pd.DataFrame(manifest).to_csv(out/"provenance.csv",index=False)
    if errors or len(manifest)!=expected or len(records)!=expected*len(policies)*2:
        raise RuntimeError("Incomplete benchmark; no summary published")
    df=pd.DataFrame(records)
    df.to_csv(out/"candidate-results.csv",index=False)
    if args.stage=="development":
        chosen,grid=select_policy(df)
        grid.to_csv(out/"grid.csv",index=False)
        lock={"revision":REVISION,"development_cases":75,"policy":asdict(chosen),
              "selection":"development macro severity top1 + detected - any_false_episode",
              "candidate_count":len(GRID)}
        (out/"policy.json").write_text(json.dumps(lock,indent=2),encoding="utf-8")
        print("V2_LOCK",json.dumps(lock),flush=True)
        for k,v in asdict(chosen).items():
            df=df[df[k].eq(v)]
    combined=pd.concat([pd.DataFrame(baseline),df],ignore_index=True)
    if len(combined)!=expected*4 or combined.duplicated(["case","version","method"]).any():
        raise RuntimeError("Incomplete selected-policy coverage")
    combined.to_csv(out/"case-results.csv",index=False)
    cols=["detected","any_false_episode","false_episodes","post_raw_hit","raw_fpr","raw_recall","grouping_miss",
          "ranked","top1","top3","top5","rr","calibration_overlap","delay_seconds","diagnosis_delay_seconds"]
    group=combined.groupby(["version","method"])
    summary=group[cols].mean().reset_index().rename(columns={"rr":"mrr"})
    summary["cases"]=group.size().to_numpy()
    summary["detected_cases"]=group.detected.sum().to_numpy()
    summary["ranked_cases"]=group.ranked.sum().to_numpy()
    summary.to_csv(out/"summary.csv",index=False)
    meta={"stage":args.stage,"dataset":str(cases.dataset.iloc[0]),"cases":expected,"loaded_rows":sum(x["rows"] for x in manifest),
          "index_sha256":index_hash,"revision":REVISION,"policy":lock["policy"],"candidate_count":len(policies)}
    (out/"metadata.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    (out/"environment.txt").write_text(subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True),encoding="utf-8")
    print("V2_METADATA",json.dumps(meta),flush=True)
    print("V2_SUMMARY",summary.to_json(orient="records"),flush=True)


if __name__=="__main__":
    main()
