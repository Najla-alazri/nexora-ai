"""Hybrid incident replay with causal persistence and explicit recovery.

Policy selection is external to replay. No case IDs or injection labels enter it.
"""
from dataclasses import dataclass
from itertools import product
import math

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src.benchmark import validate_metrics
from src.incidents import Incident, FIT_ROWS, CAL_ROWS
from src.rca import METHODS, investigate, rank_services, rank_metrics

GRID = tuple(product((.95,.99), (2.,4.), (3,5), (5,15)))
WINDOW = 120


@dataclass(frozen=True)
class Policy:
    quantile: float
    strong_ratio: float
    persistence: int
    recovery: int

    def __post_init__(self):
        if (self.quantile,self.strong_ratio,self.persistence,self.recovery) not in GRID:
            raise ValueError("Policy outside preregistered grid")


def prepare(frame):
    """Fit on first 60 rows, use next 60 for calibration; later rows never fit."""
    values=validate_metrics(frame)
    if len(values)<=FIT_ROWS+CAL_ROWS:
        raise ValueError("Need more than 120 observations")
    fit=values.iloc[:FIT_ROWS]
    cols=fit.columns[fit.count()>=30]
    if not len(cols):
        raise ValueError("No eligible metrics")
    fit=fit[cols]
    center=fit.median()
    mad=(fit-center).abs().median()*1.4826
    floor=center.abs().clip(lower=1)*1e-6
    scale=mad.where(mad>floor,fit.std(ddof=0)).clip(lower=floor)
    later=values[cols].iloc[FIT_ROWS:]
    usable=later.notna().sum(axis=1)>=math.ceil(len(cols)/2)
    # Per-metric absolute deviations retain direction-independent large shifts.
    z=((later-center)/scale).abs().where(usable,axis=0)
    model=IsolationForest(n_estimators=64,max_samples=60,random_state=42,n_jobs=1)
    model.fit(fit.fillna(center))
    ml=pd.Series(-model.score_samples(later.fillna(center)),index=later.index).where(usable)
    if ml.iloc[:CAL_ROWS].count()<30:
        raise ValueError("Insufficient calibration")
    return z,ml,int(values.index[FIT_ROWS+CAL_ROWS-1])


def signals(prepared,policy):
    z,ml,_=prepared
    # Normalize each metric against its own calibration tail; floor 3 avoids tiny thresholds.
    cal=z.iloc[:CAL_ROWS]
    limits=cal.quantile(policy.quantile).clip(lower=3.)
    limits=limits.where(cal.count()>=30)
    ratios=z.iloc[CAL_ROWS:].div(limits)
    if not limits.notna().any():
        raise ValueError("No calibrated metrics")
    stat=ratios.max(axis=1)
    ml_limit=float(ml.iloc[:CAL_ROWS].quantile(policy.quantile))
    ml_score=ml.iloc[CAL_ROWS:]
    observed=stat.notna() & ml_score.notna()
    # Strong statistical excursions alone, or statistical/ML agreement.
    hit=((stat>policy.strong_ratio)|((stat>1)&(ml_score>ml_limit))).where(observed)
    return pd.DataFrame({"stat_ratio":stat,"ml_score":ml_score,"hit":hit,
                         "leading_metric":ratios.fillna(-np.inf).idxmax(axis=1).where(stat.notna())})


def lifecycle(hit,policy,max_gap_seconds=1):
    """Open after consecutive hits; close after observed consecutive healthy rows.

    Missing data and timestamp gaps reset confirmation/recovery counters; they do not
    prove recovery. The opening timestamp is confirmation time, not backdated.
    """
    if max_gap_seconds<1:
        raise ValueError("Invalid cadence")
    events=[]
    active=False
    bad=good=0
    prev=None
    for t,v in hit.items():
        t=int(t)
        if prev is not None and t-prev>max_gap_seconds:
            bad=good=0
        prev=t
        if pd.isna(v):
            bad=good=0
            continue
        if bool(v):
            good=0
            bad+=1
            if not active and bad>=policy.persistence:
                events.append({"opened_at":t,"closed_at":None})
                active=True
        else:
            bad=0
            if active:
                good+=1
                if good>=policy.recovery:
                    events[-1]["closed_at"]=t
                    active=False
                    good=0
    return events


def replay(frame,policy,prepared=None,window=WINDOW,max_gap_seconds=1,dependencies=None):
    if not 1<=window<=7200:
        raise ValueError("Invalid window")
    prepared=prepare(frame) if prepared is None else prepared
    sig=signals(prepared,policy)
    baseline_end=prepared[2]
    events=lifecycle(sig.hit,policy,max_gap_seconds)
    values=validate_metrics(frame)
    incidents=[]
    for event in events:
        trigger=event["opened_at"]
        available=values.index[values.index>=trigger+window]
        if not len(available):
            incidents.append(Incident(trigger,None,"pending",{},None,[],float(sig.loc[trigger,"stat_ratio"])))
            continue
        published=int(available[0])
        try:
            table,edges=investigate(frame,trigger,window,dependencies,baseline_end=baseline_end)
        except ValueError:
            incidents.append(Incident(trigger,published,"insufficient evidence",{},None,[],float(sig.loc[trigger,"stat_ratio"])))
            continue
        ranks={m:rank_services(table,m) for m in METHODS}
        incidents.append(Incident(trigger,published,"ranked" if any(ranks.values()) else "abstained",
                                  ranks,table,edges,float(sig.loc[trigger,"stat_ratio"])))
    return incidents,events,sig,baseline_end


def assess(incidents,hit,onset,truth,baseline_end):
    """Evaluate only after replay, retain V1 first-new-event definition."""
    pre=[i for i in incidents if i.triggered_at<onset]
    post=[i for i in incidents if i.triggered_at>=onset]
    first=post[0] if post else None
    pre_hit=hit[hit.index<onset].dropna().astype(bool)
    post_hit=hit[hit.index>=onset].dropna().astype(bool)
    rows=[]
    for method in METHODS:
        ranking=first.ranking.get(method,[]) if first else []
        rows.append({"method":method,"detected":int(first is not None),
                     "any_false_episode":int(bool(pre)),"false_episodes":len(pre),
                     "post_raw_hit":int(post_hit.any()),
                     "raw_fpr":float(pre_hit.mean()) if len(pre_hit) else None,
                     "raw_recall":float(post_hit.mean()) if len(post_hit) else None,
                     "grouping_miss":int(post_hit.any() and first is None),
                     "ranked":int(bool(ranking)),
                     "calibration_overlap":int(baseline_end>=onset),
                     "delay_seconds":first.triggered_at-onset if first else None,
                     "diagnosis_delay_seconds":first.published_at-onset if first and first.published_at is not None and ranking else None,
                     **rank_metrics(ranking,truth)})
    return rows


def select_policy(records):
    """Use only development, maximize Top-1 + detection - any pre-alert fraction."""
    if set(records["split"])!={"development"} or set(records.dataset)!={"RE1-OB"}:
        raise ValueError("Selection requires RE1-OB development only")
    subset=records[records.method.eq("Metric severity")]
    keys=["quantile","strong_ratio","persistence","recovery"]
    if subset.duplicated(["case",*keys]).any() or not subset.groupby(keys).case.nunique().eq(75).all():
        raise ValueError("Incomplete development coverage")
    summary=subset.groupby(keys)[["top1","detected","any_false_episode","false_episodes"]].mean().reset_index()
    if len(summary)!=len(GRID):
        raise ValueError("Incomplete candidate grid")
    summary["utility"]=summary.top1+summary.detected-summary.any_false_episode
    summary=summary.sort_values(["utility","any_false_episode","false_episodes",*keys],
                                ascending=[False,True,True,True,True,True,True]).reset_index(drop=True)
    best=summary.iloc[0]
    return Policy(float(best["quantile"]),float(best.strong_ratio),int(best.persistence),int(best.recovery)),summary
