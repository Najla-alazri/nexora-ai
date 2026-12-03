"""Past-only adaptive change detection, service-scoped episodes, conservative ranking."""
from dataclasses import dataclass
from itertools import product
import numpy as np
import pandas as pd
from src.benchmark import validate_metrics

WARMUP=120
LONG=60
SHORT=10
METHODS=("Fixed Z","Rolling Z","Adaptive change")
GRID=tuple(product((4.,6.,8.),(3,5)))
RECOVERY=5
MARGIN=1.25


@dataclass(frozen=True)
class Policy:
    threshold: float
    persistence: int

    def __post_init__(self):
        if (self.threshold,self.persistence) not in GRID:
            raise ValueError("Policy outside frozen grid")


def diagnostic(frame,onset):
    """Offline development-only diagnostic. Labels never enter detection."""
    x=validate_metrics(frame)
    pre=x[x.index<onset]
    early=pre.iloc[:60]
    late=pre.iloc[120:]
    eligible=(early.count()>=30)&(late.count()>=30)
    if not eligible.any():
        return {"eligible_metrics":0,"near_constant_fraction":None,"drift_fraction":None,
                "monotone_fraction":None}
    early,late=early.loc[:,eligible],late.loc[:,eligible]
    center=early.median()
    floor=center.abs().clip(lower=1)*1e-6
    sd=early.std(ddof=0)
    scale=sd.clip(lower=floor)
    diff=pre.loc[:,eligible].diff()
    monotone=(diff.ge(0).sum()/diff.count().clip(lower=1)>=.98)&(diff.gt(0).sum()/diff.count().clip(lower=1)>=.2)
    return {"eligible_metrics":int(eligible.sum()),"near_constant_fraction":float((sd<=floor).mean()),
            "drift_fraction":float(((late.median()-center).abs()/scale>3).mean()),
            "monotone_fraction":float(monotone.mean())}


def prepare(frame):
    x=validate_metrics(frame)
    if len(x)<=WARMUP:
        raise ValueError("Need more than 120 observations")
    cols=x.columns[x.iloc[:WARMUP].count()>=60]
    if not len(cols):
        raise ValueError("No adequately observed baseline metrics")
    x=x[cols]
    initial=x.iloc[:WARMUP]
    center=initial.median()
    floor=center.abs().clip(lower=1)*.001
    sd=initial.std(ddof=0).clip(lower=floor)
    fixed=((x-center)/sd).abs()
    # Shift by one: current sample never contributes to its own baseline.
    prior=x.shift(1).rolling(LONG,min_periods=30)
    rolling=((x-prior.mean())/prior.std(ddof=0).clip(lower=floor,axis=1)).abs()
    # Identify counter-like series using only initial observations; not semantic counter proof.
    diff=initial.diff()
    counter=(diff.ge(0).sum()/diff.count().clip(lower=1)>=.98)&(diff.gt(0).sum()/diff.count().clip(lower=1)>=.2)
    transformed=x.copy()
    if counter.any():
        rates=x.loc[:,counter].diff().div(x.index.to_series().diff(),axis=0)
        # Counter resets are unknown, not negative physical rates.
        transformed.loc[:,counter]=rates.where(rates>=0)
    # Compare recent median to a disjoint preceding window. Use robust IQR and
    # a training-only numerical floor (not a confidence interval).
    init=transformed.iloc[:WARMUP]
    cfloor=init.median().abs().clip(lower=1)*.001
    history=transformed.shift(SHORT).rolling(LONG,min_periods=30)
    old=history.median()
    scale=((history.quantile(.75)-history.quantile(.25))/1.349).clip(lower=cfloor,axis=1)
    recent=transformed.rolling(SHORT,min_periods=5).median()
    change=((recent-old)/scale).abs().where(transformed.notna())
    # Service evidence is max observed metric score, with explicit 50% coverage.
    result={}
    groups={}
    for c in cols:
        groups.setdefault(c.split("_",1)[0],[]).append(c)
    for method,z in zip(METHODS,(fixed,rolling,change)):
        z=z.iloc[WARMUP:].replace([np.inf,-np.inf],np.nan)
        scores,leaders={},{}
        for service,metrics in sorted(groups.items()):
            block=z[metrics]
            valid=block.notna().sum(axis=1)>=max(1,int(np.ceil(len(metrics)/2)))
            scores[service]=block.max(axis=1).where(valid)
            leaders[service]=block.fillna(-np.inf).idxmax(axis=1).where(valid)
        result[method]=(pd.DataFrame(scores),pd.DataFrame(leaders))
    return result,int(x.index[WARMUP-1]),int(counter.sum())


def replay(prepared,method,policy,max_gap_seconds=1):
    """Independent service lifecycle; evidence and ranking at confirmation, no future."""
    scores,leaders=prepared[0][method]
    events=[]
    for service in scores:
        bad=good=0
        active=None
        prev=None
        for t,value,metric in zip(scores.index,scores[service],leaders[service]):
            t=int(t)
            if prev is not None and t-prev>max_gap_seconds:
                bad=good=0
            prev=t
            if pd.isna(value):
                bad=good=0
                continue
            if active is None:
                bad=bad+1 if value>policy.threshold else 0
                if bad>=policy.persistence:
                    active={"service":service,"opened_at":t,"closed_at":None,
                            "score":float(value),"metric":str(metric)}
                    events.append(active)
                    bad=good=0
            else:
                good=good+1 if value<policy.threshold/2 else 0
                if good>=RECOVERY:
                    active["closed_at"]=t
                    active=None
                    bad=good=0
    events.sort(key=lambda e:(e["opened_at"],e["service"]))
    # At each confirmation instant, rank supported services only. Abstain on
    # weak separation; scores are not probabilities or proof of causation.
    rankings={}
    for t in sorted({e["opened_at"] for e in events}):
        row=scores.loc[t].dropna()
        ranked=row[row>policy.threshold].sort_values(ascending=False,kind="stable")
        if len(ranked)>1 and ranked.iloc[0]<MARGIN*ranked.iloc[1]:
            rankings[t]=[]
        else:
            rankings[t]=ranked.index.tolist()
    return events,rankings,scores


def assess(result,onset,truth,baseline_end,threshold):
    events,ranks,scores=result
    pre=[e for e in events if e["opened_at"]<onset]
    post=[e for e in events if e["opened_at"]>=onset]
    t=post[0]["opened_at"] if post else None
    rank=ranks[t] if t is not None else []
    pos=rank.index(truth)+1 if truth in rank else None
    raw=scores.max(axis=1)
    pre_raw=raw[raw.index<onset].dropna()
    post_raw=raw[raw.index>=onset].dropna()
    return {"detected":int(t is not None),"any_false_episode":int(bool(pre)),
            "false_episodes":len(pre),"raw_fpr":float(pre_raw.gt(threshold).mean()) if len(pre_raw) else None,
            "raw_recall":float(post_raw.gt(threshold).mean()) if len(post_raw) else None,
            "coverage":float(raw.notna().mean()),"root_service_detected":int(any(e["service"]==truth for e in post)),
            "ranked":int(bool(rank)),"top1":int(pos==1),"top3":int(pos is not None and pos<=3),
            "mrr":1/pos if pos else 0.,"delay_seconds":t-onset if t is not None else None,
            "calibration_overlap":int(baseline_end>=onset)}


def select(records):
    if set(records.dataset)!={"RE1-OB"} or set(records.split)!={"development"}:
        raise ValueError("Development only")
    keys=["method","threshold","persistence"]
    if records.duplicated(["case",*keys]).any() or not records.groupby(keys).case.nunique().eq(75).all():
        raise ValueError("Incomplete candidates")
    table=records.groupby(keys)[["top1","detected","any_false_episode","false_episodes","raw_fpr"]].mean().reset_index()
    if len(table)!=len(METHODS)*len(GRID):
        raise ValueError("Incomplete grid")
    table["utility"]=table.top1+table.detected-table.any_false_episode-table.raw_fpr
    table=table.sort_values(["utility","false_episodes","threshold","persistence"],ascending=[False,True,False,False])
    policies={}
    for m in METHODS:
        best=table[table.method.eq(m)].iloc[0]
        policies[m]={"threshold":float(best.threshold),"persistence":int(best.persistence)}
    return policies,table
