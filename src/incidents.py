"""Fixed-budget chronological detection and incident investigation.

No injection timestamp, case name or ground-truth service is passed to replay.
"""
from dataclasses import dataclass
import math
import pandas as pd
from sklearn.ensemble import IsolationForest
from src.benchmark import validate_metrics
from src.rca import investigate, rank_services, rank_metrics, METHODS

FIT_ROWS=60
CAL_ROWS=60
QUANTILE=.95
QUIET_SECONDS=120
WINDOW_SECONDS=120


@dataclass
class Incident:
    triggered_at: int
    published_at: int | None
    status: str
    ranking: dict
    evidence: pd.DataFrame | None
    edges: list
    trigger_score: float


def detector(frame):
    """Fit first 60 observations, calibrate next 60, score subsequent rows only."""
    values=validate_metrics(frame)
    if len(values)<=FIT_ROWS+CAL_ROWS:
        raise ValueError("Need more than 120 chronological observations")
    fit=values.iloc[:FIT_ROWS]
    cols=fit.columns[fit.count()>=30]
    if not len(cols):
        raise ValueError("No adequately observed calibration metrics")
    fit=fit[cols]
    center=fit.median()
    later=values[cols].iloc[FIT_ROWS:]
    usable=later.notna().sum(axis=1)>=math.ceil(len(cols)/2)
    model=IsolationForest(n_estimators=64,max_samples=min(256,len(fit)),random_state=42,n_jobs=1)
    model.fit(fit.fillna(center))
    scores=pd.Series(-model.score_samples(later.fillna(center)),index=later.index).where(usable)
    cal=scores.iloc[:CAL_ROWS].dropna()
    if len(cal)<30:
        raise ValueError("Insufficient calibration observations")
    threshold=float(cal.quantile(QUANTILE))
    score=scores.iloc[CAL_ROWS:]
    # Strict comparison avoids alarms on unchanged, tied calibration scores.
    return score,threshold,int(values.index[FIT_ROWS+CAL_ROWS-1])


def episode_starts(score, threshold, quiet_seconds=QUIET_SECONDS):
    """A new episode starts after >quiet_seconds without an above-threshold observation."""
    last=None
    triggers=[]
    for t,v in score.items():
        if pd.notna(v) and v>threshold:
            if last is None or t-last>quiet_seconds:
                triggers.append(int(t))
            last=t
    return triggers


def replay(frame, window_seconds=WINDOW_SECONDS, quiet_seconds=QUIET_SECONDS, dependencies=None):
    """Rank once after each trigger's fixed window; no scoring with future rows."""
    if not 1<=window_seconds<=7200 or not 1<=quiet_seconds<=7200:
        raise ValueError("Invalid timing")
    score,threshold,baseline_end=detector(frame)
    values=validate_metrics(frame)
    incidents=[]
    for trigger in episode_starts(score,threshold,quiet_seconds):
        due=trigger+window_seconds
        available=values.index[values.index>=due]
        if not len(available):
            incidents.append(Incident(trigger,None,"pending",{},None,[],float(score.loc[trigger])))
            continue
        published=int(available[0])
        try:
            table,edges=investigate(frame,trigger,window_seconds,dependencies,baseline_end=baseline_end)
        except ValueError:
            incidents.append(Incident(trigger,published,"insufficient evidence",{},None,[],float(score.loc[trigger])))
            continue
        ranks={m:rank_services(table,m) for m in METHODS}
        incidents.append(Incident(trigger,published,"ranked" if any(ranks.values()) else "abstained",
                                  ranks,table,edges,float(score.loc[trigger])))
    return incidents,score,threshold,baseline_end


def evaluate_incidents(incidents, onset, truth, baseline_end):
    """Label only after replay. First NEW trigger at/after injection, misses count zero."""
    pre=[i for i in incidents if i.triggered_at<onset]
    post=[i for i in incidents if i.triggered_at>=onset]
    first=post[0] if post else None
    records=[]
    for method in METHODS:
        ranking=first.ranking.get(method,[]) if first else []
        records.append({"method":method,"detected":int(first is not None),
                        "false_episodes":len(pre),"any_false_episode":int(bool(pre)),
                        "post_episodes":len(post),"calibration_overlap":int(baseline_end>=onset),
                        "detection_delay_seconds":first.triggered_at-onset if first else None,
                        "diagnosis_delay_seconds":first.published_at-onset if first and first.published_at is not None and ranking else None,
                        "ranking":ranking,**rank_metrics(ranking,truth)})
    return records
