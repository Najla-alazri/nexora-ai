"""Fixed synthetic evaluation, no optimization or RCAEval holdout access."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import pandas as pd

from src.predictive import METHODS,REGIMES,SEEDS,ORIGINS,HORIZON,synthetic,walk_forward,summarize


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("data/processed/predictive"))
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    forecasts,alerts=[],[]
    for regime in REGIMES:
        for seed in SEEDS:
            frame=synthetic(regime,seed)
            for method in METHODS:
                a,b=walk_forward(frame,method)
                forecasts.append(a.assign(regime=regime,seed=seed,method=method))
                alerts.append(b.assign(regime=regime,seed=seed,method=method))
        print("Completed",regime,flush=True)
    rows=pd.concat(forecasts,ignore_index=True)
    events=pd.concat(alerts,ignore_index=True)
    expected=len(REGIMES)*len(SEEDS)*len(METHODS)*len(ORIGINS)
    if len(events)!=expected or len(rows)!=expected*HORIZON:
        raise RuntimeError("Incomplete evaluation")
    summary=[]
    for method in METHODS:
        for regime in ("All",*REGIMES):
            a=rows[rows.method.eq(method)]
            b=events[events.method.eq(method)]
            if regime!="All":
                a=a[a.regime.eq(regime)]
                b=b[b.regime.eq(regime)]
            summary.append({"method":method,"regime":regime,**summarize(a,b)})
    lead_summary=[]
    for (m,lead),g in rows.groupby(["method","lead"]):
        lead_summary.append({"method":m,"lead":int(lead),"mae":float((g.actual-g.point).abs().mean()),
                             "coverage":float(((g.actual>=g.lower)&(g.actual<=g.upper)).mean())})
    metadata={"data":"synthetic only","regimes":list(REGIMES),"seeds":list(SEEDS),"origins":list(ORIGINS),
              "horizon":HORIZON,"series":len(REGIMES)*len(SEEDS),"forecast_points":len(rows),
              "origin_method_records":len(events),"threshold":85}
    payload={"metadata":metadata,"summary":summary,"lead_summary":lead_summary}
    (args.output/"summary.json").write_text(json.dumps(payload,indent=2,allow_nan=False),encoding="utf-8")
    rows.to_csv(args.output/"forecast-points.csv",index=False)
    events.to_csv(args.output/"warning-origins.csv",index=False)
    (args.output/"environment.txt").write_text(subprocess.check_output([sys.executable,"-m","pip","freeze"],text=True),encoding="utf-8")
    print("PREDICTIVE_METADATA",json.dumps(metadata),flush=True)
    print("PREDICTIVE_SUMMARY",json.dumps(summary,allow_nan=False),flush=True)
    print("PREDICTIVE_LEADS",json.dumps(lead_summary,allow_nan=False),flush=True)


if __name__=="__main__":
    main()
