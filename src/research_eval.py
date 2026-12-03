"""Frozen Phase 7 ablations; preserve existing research engines."""
import math
import numpy as np
import pandas as pd
from src.incidents_v3 import prepare as prepare_v3, replay, Policy
from src.evidence_fusion import alerts, assess, Policy as FusionPolicy
from src.benchmark import validate_metrics

METHODS=("Fixed Z","Rolling Z","Adaptive only","Evidence fusion","Any evidence","All evidence","Fusion without grouping")
POLICY=FusionPolicy(8,5)
METRICS=("detection","top1","false_per_hour","alert_precision")


def scores(frame):
    raw,_,_=prepare_v3(frame)
    scaled=[]
    for name in ("Fixed Z","Rolling Z","Adaptive change"):
        x=raw[name][0]
        if len(x)<=60:
            raise ValueError("Need more than 180 chronological observations")
        cal=x.iloc[:60]
        q=cal.quantile(.95).clip(lower=1.).where(cal.count()>=30)
        scaled.append(4*x.iloc[60:].div(q))
    stack=np.stack([x.to_numpy() for x in scaled])
    valid=np.isfinite(stack).all(axis=0)
    ordered=np.sort(stack,axis=0)
    def table(x):
        return pd.DataFrame(x,index=scaled[0].index,columns=scaled[0].columns).where(valid)
    out={m:table(stack[i]) for i,m in enumerate(METHODS[:3])}
    out.update({"Evidence fusion":table(ordered[1]),"Any evidence":table(ordered[2]),
                "All evidence":table(ordered[0]),"Fusion without grouping":table(ordered[1])})
    return out,int(raw["Fixed Z"][0].index[59])


def ungrouped(prepared):
    x=prepared[0]["Fusion without grouping"]
    leaders=pd.DataFrame({s:[s+"_score"]*len(x) for s in x},index=x.index)
    events,ranks,_=replay(({"Fusion without grouping":(x,leaders)},prepared[1],0),
                          "Fusion without grouping",Policy(8,5))
    # One notification per service confirmation, including simultaneous confirmations.
    return [{"time":e["opened_at"],"service":e["service"],"ranking":ranks[e["opened_at"]]} for e in events],events,x


def empty(reason,possible=0,overlap=0):
    return {"matched":0,"alerts":0,"unmatched":0,"pre_alerts":0,"pre_observed_seconds":0,
            "pre_possible_seconds":possible,"pre_service_events":0,"ranked":0,"top1":0,"top3":0,
            "mrr":0.,"delay_seconds":None,"coverage":0.,"pre_raw_fpr":None,"calibration_overlap":overlap,
            "failure":reason,"supported":0}


def evaluate(frame,onset,truth):
    x=validate_metrics(frame)
    if len(x)<=180:
        return {m:empty("insufficient warmup",overlap=int(x.index[-1]>=onset)) for m in METHODS}
    if onset<x.index[0] or onset>x.index[-1]:
        return {m:empty("injection outside recording") for m in METHODS}
    if x.index[180-1]>=onset:
        return {m:empty("calibration overlaps injection",overlap=1) for m in METHODS}
    # Cadence assumption: row count represents observed seconds only at integer-second sampling.
    # Gaps reset persistence, but are never filled or counted as observed seconds.
    try:
        prepared=scores(frame)
    except ValueError as exc:
        if str(exc)!="No adequately observed baseline metrics":
            raise
        return {m:empty("insufficient baseline metrics",int((x.index[180:]<onset).sum())) for m in METHODS}
    out={}
    for m in METHODS:
        result=ungrouped(prepared) if m==METHODS[-1] else alerts(prepared,m,POLICY)
        a=assess(result,onset,truth,prepared[1],8)
        notifications,events,score=result
        within=score.loc[(score.index>=onset)&(score.index<onset+300)]
        any_event=any(onset<=e["opened_at"]<onset+300 for e in events)
        if not within.notna().any().any():
            reason="no observable matching window"
        elif not a["matched"]:
            if any_event:
                reason="suppressed confirmation"
            elif within.gt(8).any().any():
                reason="threshold hit without new confirmation"
            else:
                reason="no threshold hit"
        elif not a["ranked"]:
            reason="ranking abstained"
        elif not a["top1"]:
            reason="incorrect leading service"
        else:
            reason="correct leading service"
        out[m]={**a,"failure":reason,"supported":1}
    return out


def _metrics(a):
    # [cases, matched, top1, pre alerts, pre seconds, alerts]
    n,matched,top1,pre,seconds,alerts_count=np.moveaxis(np.asarray(a,dtype=float),-1,0)
    with np.errstate(divide="ignore",invalid="ignore"):
        return np.stack((matched/n,top1/n,3600*pre/seconds,matched/alerts_count),axis=-1)


def aggregate(df):
    records=[]
    for (cohort,m),g in df.groupby(["dataset","method"],sort=True):
        total=[len(g),g.matched.sum(),g.top1.sum(),g.pre_alerts.sum(),g.pre_observed_seconds.sum(),g.alerts.sum()]
        vals=_metrics(total)
        records.append({"dataset":cohort,"method":m,"cases":len(g),"supported":int(g.supported.sum()),
                        "matched_cases":int(g.matched.sum()),"top1_cases":int(g.top1.sum()),"alerts":int(g.alerts.sum()),
                        "pre_alerts":int(g.pre_alerts.sum()),"pre_seconds":int(g.pre_observed_seconds.sum()),
                        "calibration_overlaps":int(g.calibration_overlap.sum()),
                        "coverage":float(g.coverage.mean()),"mrr":float(g.mrr.mean()),
                        "median_delay":float(g.delay_seconds.median()) if g.matched.sum() else None,
                        **{k:float(v) if math.isfinite(v) else None for k,v in zip(METRICS,vals)}})
    return records


def paired_bootstrap(df,reps=2000,seed=7102026):
    """Resample root-service/fault clusters jointly, within each cohort."""
    rows=[]
    for dataset,g in df.groupby("dataset",sort=True):
        clusters=sorted(set(zip(g.root,g.fault)))
        arrays={}
        for m in METHODS:
            data=g[g.method.eq(m)]
            if data.case.duplicated().any() or set(data.case)!=set(g.case):
                raise ValueError("Incomplete paired records")
            blocks=[]
            for root,fault in clusters:
                z=data[data.root.eq(root)&data.fault.eq(fault)]
                blocks.append([len(z),z.matched.sum(),z.top1.sum(),z.pre_alerts.sum(),z.pre_observed_seconds.sum(),z.alerts.sum()])
            arrays[m]=np.array(blocks,dtype=float)
        rng=np.random.default_rng(seed)
        samples=rng.integers(0,len(clusters),size=(reps,len(clusters)))
        for comparator in METHODS:
            if comparator=="Evidence fusion":
                continue
            a,b=arrays["Evidence fusion"],arrays[comparator]
            point=_metrics(a.sum(axis=0))-_metrics(b.sum(axis=0))
            draws=_metrics(a[samples].sum(axis=1))-_metrics(b[samples].sum(axis=1))
            for j,k in enumerate(METRICS):
                v=draws[:,j]
                finite=v[np.isfinite(v)]
                # Refuse intervals with more than 5% undefined resamples.
                interval=np.quantile(finite,[.025,.975]) if len(finite)>=.95*reps else [np.nan,np.nan]
                rows.append({"dataset":dataset,"comparator":comparator,"metric":k,
                             "delta":float(point[j]) if np.isfinite(point[j]) else None,
                             "lower":float(interval[0]) if np.isfinite(interval[0]) else None,
                             "upper":float(interval[1]) if np.isfinite(interval[1]) else None,
                             "clusters":len(clusters),"valid_resamples":len(finite),"replicates":reps})
    return rows


def failures(df):
    return df.groupby(["dataset","method","failure"]).size().rename("cases").reset_index().to_dict("records")
