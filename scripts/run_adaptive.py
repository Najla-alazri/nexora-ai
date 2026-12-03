"""Development selection then one locked fresh synthetic cohort."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd
from src.adaptive_forecast import (GRID,REGIMES,DEV_SEEDS,TEST_SEEDS,ORIGINS,HORIZON,METHODS,
    Policy,synthetic,evaluate_series,summary,warning_summary,select)


def run(stage,policy,methods):
    points,events,manifest=[],[],[]
    seeds=DEV_SEEDS if stage=="development" else TEST_SEEDS
    for regime in REGIMES:
        for seed in seeds:
            f=synthetic(regime,seed)
            a,b=evaluate_series(f,policy,methods)
            points.append(a.assign(regime=regime,seed=seed))
            events.append(b.assign(regime=regime,seed=seed))
            manifest.append({"regime":regime,"seed":seed,"sha256":hashlib.sha256(f.to_csv(index=False).encode()).hexdigest()})
    p,e=pd.concat(points,ignore_index=True),pd.concat(events,ignore_index=True)
    count=len(seeds)*len(REGIMES)*len(methods)*len(ORIGINS)
    if len(p)!=count*HORIZON or len(e)!=count*3:
        raise RuntimeError("Incomplete evaluation")
    return p,e,manifest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--stage",required=True,choices=["development","holdout"])
    args=parser.parse_args()
    out=Path("data/processed/adaptive")/args.stage
    out.mkdir(parents=True,exist_ok=True)
    if args.stage=="development":
        grid=[]
        for candidate in GRID:
            p,e,_=run("development",Policy(*candidate),("Adaptive",))
            grid.append({"stage":"development","policy":list(candidate),**summary(p,e)[0]})
            print("CANDIDATE",json.dumps(grid[-1]),flush=True)
        chosen=select(grid)
        lock={"policy":chosen,"development_seeds":list(DEV_SEEDS),"holdout_seeds":list(TEST_SEEDS),
              "objective":"MAE + 10*max(0,0.9-coverage)"}
        (out/"grid.json").write_text(json.dumps(grid,indent=2))
        print("ADAPT_LOCK",json.dumps(lock),flush=True)
    else:
        lock=json.loads(Path("experiments/adaptive_policy_lock.json").read_text())
        if lock["development_seeds"]!=list(DEV_SEEDS) or lock["holdout_seeds"]!=list(TEST_SEEDS) or set(DEV_SEEDS)&set(TEST_SEEDS):
            raise ValueError("Invalid cohort lock")
        chosen=lock["policy"]
    p,e,manifest=run(args.stage,Policy(*chosen),METHODS)
    if args.stage=="holdout":
        dev=json.loads(Path("experiments/adaptive_development_summary.json").read_text())
        if set(x["sha256"] for x in manifest)&set(x["sha256"] for x in dev["manifest"]):
            raise ValueError("Duplicate development recording")
    metadata={"stage":args.stage,"series":len(manifest),"points":len(p),"warning_records":len(e),
              "policy":chosen,"horizon":HORIZON,"origins":list(ORIGINS),"synthetic":True}
    by_regime=[{"regime":name,**row} for name in REGIMES for row in summary(p[p.regime==name],e[e.regime==name])]
    payload={"metadata":metadata,"summary":summary(p,e),"warnings":warning_summary(e),"regimes":by_regime,"manifest":manifest}
    (out/"summary.json").write_text(json.dumps(payload,indent=2,allow_nan=False))
    p.to_csv(out/"points.csv",index=False)
    e.to_csv(out/"warnings.csv",index=False)
    for key,value in payload.items():
        print("ADAPT_"+key.upper(),json.dumps(value,allow_nan=False),flush=True)


if __name__=="__main__":
    main()
