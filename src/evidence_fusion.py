"""Empirical calibration and corroboration, with common alert matching."""
from dataclasses import dataclass
from itertools import product

import numpy as np
import pandas as pd

from src.incidents_v3 import prepare as prepare_v3, replay as replay_v3, Policy as V3Policy

METHODS=("Fixed Z","Rolling Z","Evidence fusion")
GRID=tuple(product((4.,6.,8.),(3,5)))
CAL=60
GROUP_SECONDS=30
MATCH_SECONDS=300


@dataclass(frozen=True)
class Policy:
    threshold: float
    persistence: int

    def __post_init__(self):
        if (self.threshold,self.persistence) not in GRID:
            raise ValueError("Policy outside development grid")


def prepare(frame):
    """Calibrate per-service score scales on the next 60 rows after V3 warmup."""
    data,_,_=prepare_v3(frame)
    raw=[data[m][0] for m in ("Fixed Z","Rolling Z","Adaptive change")]
    if len(raw[0])<=CAL:
        raise ValueError("Need more than 180 chronological observations")
    scaled=[]
    for score in raw:
        calibration=score.iloc[:CAL]
        q=calibration.quantile(.95).clip(lower=1.)
        q=q.where(calibration.count()>=30)
        scaled.append(4*score.iloc[CAL:].div(q))
    # Require all three detectors to be observable for a fair comparison.
    stack=np.stack([s.to_numpy() for s in scaled])
    valid=np.isfinite(stack).all(axis=0)
    second=np.sort(stack,axis=0)[1]
    fused=pd.DataFrame(second,index=scaled[0].index,columns=scaled[0].columns).where(valid)
    result={m:s.where(valid) for m,s in zip(METHODS[:2],scaled[:2])}
    result[METHODS[2]]=fused
    return result,int(raw[0].index[CAL-1])


def alerts(prepared,method,policy,max_gap_seconds=1):
    """Confirm service episodes, then suppress duplicate notifications for 30 seconds.

    Each notification is an immutable snapshot at its first confirmation.
    Suppressed events do not extend the notification window.
    """
    scores=prepared[0][method]
    leaders=pd.DataFrame({s:[s+"_score"]*len(scores) for s in scores},index=scores.index)
    events,ranks,_=replay_v3(({method:(scores,leaders)},prepared[1],0),method,
                             V3Policy(policy.threshold,policy.persistence),max_gap_seconds)
    notifications=[]
    for event in events:
        t=event["opened_at"]
        if notifications and t-notifications[-1]["time"]<GROUP_SECONDS:
            continue
        row=scores.loc[t].dropna()
        notifications.append({"time":t,"service":event["service"],"ranking":ranks[t],
                              "evidence":{s:float(v) for s,v in row.items() if v>policy.threshold}})
    return notifications,events,scores


def assess(result,onset,truth,baseline_end,threshold):
    """One match per recording in [onset, onset+300s); all others unmatched.

    Pre-injection observed seconds are credited only for scored rows (1s cadence).
    No onset or truth is used in generating notifications.
    """
    notifications,events,scores=result
    times=[a["time"] for a in notifications]
    matched=next((a for a in notifications if onset<=a["time"]<onset+MATCH_SECONDS),None)
    rank=matched["ranking"] if matched else []
    pos=rank.index(truth)+1 if truth in rank else None
    pre=sum(t<onset for t in times)
    raw=scores.max(axis=1)
    pre_raw=raw[raw.index<onset]
    exposure=int(pre_raw.notna().sum())
    total_pre=len(pre_raw)
    return {"matched":int(matched is not None),"alerts":len(times),
            "unmatched":len(times)-int(matched is not None),"pre_alerts":pre,
            "pre_observed_seconds":exposure,"pre_possible_seconds":total_pre,
            "pre_service_events":sum(e["opened_at"]<onset for e in events),
            "ranked":int(bool(rank)),"top1":int(pos==1),"top3":int(pos is not None and pos<=3),
            "mrr":1/pos if pos else 0.,"delay_seconds":matched["time"]-onset if matched else None,
            "coverage":float(raw.notna().mean()),
            "pre_raw_fpr":float(pre_raw.dropna().gt(threshold).mean()) if exposure else None,
            "calibration_overlap":int(baseline_end>=onset)}


def summarize(df,keys):
    rows=[]
    for key,g in df.groupby(keys,sort=True):
        key=(key,) if not isinstance(key,tuple) else key
        n=len(g)
        count=int(g.alerts.sum())
        matches=int(g.matched.sum())
        sec=int(g.pre_observed_seconds.sum())
        pre=int(g.pre_alerts.sum())
        rows.append({**dict(zip(keys,key)),"cases":n,"matched_cases":matches,
                     "detection":matches/n,"alerts":count,"unmatched_alerts":int(g.unmatched.sum()),
                     "alert_precision":matches/count if count else 0.,
                     "pre_alerts":pre,"pre_observed_seconds":sec,
                     "pre_possible_seconds":int(g.pre_possible_seconds.sum()),
                     "false_per_hour":3600*pre/sec if sec else None,
                     "mean_pre_service_events":float(g.pre_service_events.mean()),
                     "top1":float(g.top1.mean()),"top3":float(g.top3.mean()),"mrr":float(g.mrr.mean()),
                     "ranked_cases":int(g.ranked.sum()),
                     "top1_given_rank":float(g.top1.sum()/g.ranked.sum()) if g.ranked.sum() else None,
                     "mean_delay":float(g.delay_seconds.mean()) if matches else None,
                     "median_delay":float(g.delay_seconds.median()) if matches else None,
                     "coverage":float(g.coverage.mean()),
                     "pre_raw_fpr":float(g.pre_raw_fpr.mean()) if g.pre_raw_fpr.notna().any() else None,
                     "calibration_overlaps":int(g.calibration_overlap.sum())})
    return pd.DataFrame(rows)


def select(records):
    if set(records.dataset)!={"RE1-OB"} or set(records.split)!={"development"}:
        raise ValueError("Development only")
    keys=["method","threshold","persistence"]
    if records.duplicated(["case",*keys]).any() or not records.groupby(keys).case.nunique().eq(75).all():
        raise ValueError("Incomplete development grid")
    table=summarize(records,keys)
    if len(table)!=len(METHODS)*len(GRID) or table.false_per_hour.isna().any():
        raise ValueError("Missing candidate or exposure")
    # Explicit engineering trade-off: 10 false alerts/hour costs one utility unit.
    table["utility"]=table.detection+table.top1+table.alert_precision-table.false_per_hour/10
    table=table.sort_values(["utility","false_per_hour","threshold","persistence"],
                            ascending=[False,True,False,False])
    policies={}
    for m in METHODS:
        best=table[table.method.eq(m)].iloc[0]
        policies[m]={"threshold":float(best.threshold),"persistence":int(best.persistence)}
    return policies,table
