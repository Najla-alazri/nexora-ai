"""Run fixed known-onset RCA on all 125 pinned RE1-OB cases."""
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
from src.rca import METHODS, WINDOW_SECONDS, EDGE_THRESHOLD, GRAPH_WEIGHT, investigate, rank_services, rank_metrics


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,default=Path("data/raw/rcaeval"))
    parser.add_argument("--output",type=Path,default=Path("data/processed/rca"))
    parser.add_argument("--offline",action="store_true")
    args=parser.parse_args()
    root=args.cache/REVISION
    args.output.mkdir(parents=True,exist_ok=True)

    def obtain(relative):
        target=root/relative
        if not target.exists():
            if args.offline:
                raise FileNotFoundError(target)
            download(f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{relative}",target)
        return target,hashlib.sha256(target.read_bytes()).hexdigest()

    index,index_hash=obtain("cases.parquet")
    cases=split_cases(pd.read_parquet(index))
    cases.to_csv(args.output/"splits.csv",index=False)

    def process(row):
        case=row.case
        if not re.fullmatch(r"re1ob_[a-zA-Z0-9-]+_(cpu|mem|disk|delay|loss)_[1-5]",case):
            raise ValueError("Unexpected case directory")
        path,digest=obtain(f"{case}/metrics.parquet")
        ip,ih=obtain(f"{case}/inject_time.txt")
        frame=pd.read_parquet(path)
        onset=int(ip.read_text().strip())
        if onset!=row.inject_time or len(frame)!=row.n_timesteps or frame.shape[1]-1!=row.n_metrics:
            raise ValueError("Case index mismatch")
        table,edges=investigate(frame,onset)
        # Ground-truth service is consulted only after ranking.
        results=[]
        for method in METHODS:
            ranking=rank_services(table,method)
            results.append({"case":case,"split":row.split,"fault":row.fault,
                            "truth":row.root_cause_service,"method":method,
                            "ranking":json.dumps(ranking),"truth_observed":int(row.root_cause_service in set(table.service)),
                            "edges":len(edges),**rank_metrics(ranking,row.root_cause_service)})
        return results,{"case":case,"metrics_sha256":digest,"inject_sha256":ih,"rows":len(frame)}

    records,provenance,errors=[],[],[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[(row,pool.submit(process,row)) for row in cases.itertuples(index=False)]
        for row,future in futures:
            try:
                result,manifest=future.result()
                records.extend(result)
                provenance.append(manifest)
                print(f"OK {row.split} {row.case}",flush=True)
            except Exception as exc:
                errors.append({"case":row.case,"error":str(exc)})
                print(f"ERROR {row.case}: {exc}",flush=True)
    (args.output/"errors.json").write_text(json.dumps(errors,indent=2),encoding="utf-8")
    pd.DataFrame(provenance).to_csv(args.output/"provenance.csv",index=False)
    if errors or len(provenance)!=125:
        raise RuntimeError(f"Incomplete RCA benchmark: {len(provenance)}/125")
    df=pd.DataFrame(records)
    if len(df)!=250 or df.duplicated(["case","method"]).any():
        raise RuntimeError("Incomplete ranking records")
    df.to_csv(args.output/"case-results.csv",index=False)
    summary=df.groupby(["split","method"])[["top1","top3","top5","rr","truth_observed","abstained"]].mean().reset_index().rename(columns={"rr":"mrr"})
    summary["cases"]=df.groupby(["split","method"]).size().to_numpy()
    summary.to_csv(args.output/"summary.csv",index=False)
    meta={"dataset":"RE1-OB","revision":REVISION,"index_sha256":index_hash,"cases":125,
          "loaded_rows":sum(p["rows"] for p in provenance),"window_seconds":WINDOW_SECONDS,
          "edge_threshold":EDGE_THRESHOLD,"graph_weight":GRAPH_WEIGHT,"mode":"known injection onset, not end-to-end detection"}
    (args.output/"metadata.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    (args.output/"environment.txt").write_text(subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True),encoding="utf-8")
    print("RCA_METADATA",json.dumps(meta),flush=True)
    print("RCA_SUMMARY",summary.to_json(orient="records"),flush=True)


if __name__=="__main__":
    main()
