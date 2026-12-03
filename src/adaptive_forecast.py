"""Chronological adaptive forecasting; fixed synthetic research protocol."""
from copy import deepcopy
from dataclasses import dataclass
from itertools import product
import math

import numpy as np
import pandas as pd

from src.predictive import validate, _point, METHODS as OLD_METHODS
from src.advanced_twin import evaluate, validate as validate_twin
from src.investigation import digest

BASELINES=(*OLD_METHODS,"Seasonal naive")
METHODS=(*BASELINES,"Adaptive")
GRID=tuple(product((30,60),(2.,3.)))
PERIOD=60
HORIZON=30
ORIGINS=tuple(range(240,391,15))
REGIMES=("Stable","Rising","Seasonal","Jump","Reversal","Mixed")
DEV_SEEDS=tuple(range(2000,2005))
TEST_SEEDS=tuple(range(3000,3010))


@dataclass(frozen=True)
class Policy:
    lookback: int
    drift_ratio: float

    def __post_init__(self):
        if (self.lookback,self.drift_ratio) not in GRID:
            raise ValueError("Policy outside development grid")


def synthetic(regime,seed,n=450):
    if regime not in REGIMES:
        raise ValueError("Unknown regime")
    rng=np.random.default_rng(seed)
    t=np.arange(n,dtype=float)
    period=rng.choice([48,60,72])
    change=rng.integers(270,321)
    level=rng.uniform(42,58)
    slope=rng.uniform(.12,.20)
    wave=rng.uniform(12,22)*np.sin(2*np.pi*t/period+rng.uniform(0,2*np.pi))
    if regime=="Stable":
        y=np.full(n,level)
    elif regime=="Rising":
        y=level-20+slope*t
    elif regime=="Seasonal":
        y=level+15+wave
    elif regime=="Jump":
        y=level+rng.uniform(25,40)*(t>=change)
    elif regime=="Reversal":
        y=level-15+slope*t-2*slope*np.maximum(t-change,0)
    else:
        y=level-15+.12*t+wave+rng.uniform(8,18)*(t>=change)
    noise=rng.normal(0,rng.uniform(1,3),n)
    return pd.DataFrame({"timestamp":pd.date_range("2026-02-01",periods=n,freq="min",tz="UTC"),
                         "value":np.clip(y+noise,0,100)})


def issue_history(values,horizon,policy,period=PERIOD):
    """At prefix length i, full-horizon selection labels satisfy j+horizon<=i.
    Drift uses only matured one-step errors from previously issued adaptive forecasts.
    """
    if type(horizon) is not int or not 1<=horizon<=60 or type(period) is not int or not 5<=period<=120:
        raise ValueError("Invalid horizon or seasonal period")
    v=np.asarray(values,dtype=float)
    if v.ndim!=1 or not np.isfinite(v).all() or np.any((v<0)|(v>100)):
        raise ValueError("Invalid utilization")
    start=max(60,period)
    n=len(v)
    base=np.full((n+1,len(BASELINES),horizon),np.nan)
    adaptive=np.full((n+1,horizon),np.nan)
    chosen={}
    drifting={}
    for i in range(start,n+1):
        for k,m in enumerate(OLD_METHODS):
            base[i,k]=_point(v[:i],m,horizon)
        base[i,3]=v[i-period+np.arange(horizon)%period]
        # Use equally weighted, fully matured H-step errors for all candidates.
        last=i-horizon
        first=max(start,last-policy.lookback+1)
        if last-first+1>=10:
            ids=np.arange(first,last+1)
            actual=v[ids[:,None]+np.arange(horizon)]
            errors=np.abs(base[ids]-actual[:,None,:]).mean(axis=(0,2))
            k=int(np.argmin(errors))
        else:
            k=0
        # Compare recent 10 issued one-step errors to the preceding 40.
        drift=False
        if i-start>=50:
            e=np.abs(v[i-50:i]-adaptive[i-50:i,0])
            drift=bool(e[-10:].mean()>policy.drift_ratio*max(1.,e[:-10].mean()))
        if drift:
            k=0
        adaptive[i]=base[i,k]
        chosen[i]=BASELINES[k]
        drifting[i]=drift
    return base,adaptive,chosen,drifting,start


def at_origin(values,history,origin,method,horizon):
    base,adaptive,chosen,drift,start=history
    pred=adaptive if method=="Adaptive" else base[:,BASELINES.index(method)]
    if origin<start+horizon+19 or origin>len(values):
        raise ValueError("Insufficient matured calibration history")
    center=pred[origin]
    widths=[]
    for h in range(1,horizon+1):
        last=origin-h
        ids=np.arange(max(start,last-79),last+1)
        err=np.abs(pred[ids,h-1]-values[ids+h-1])
        rank=min(len(err),math.ceil((len(err)+1)*.9))
        widths.append(float(np.sort(err)[rank-1]))
    radius=np.asarray(widths)*(1.5 if method=="Adaptive" and drift[origin] else 1.)
    return pd.DataFrame({"lead":np.arange(1,horizon+1),"point":center,
                         "lower":np.maximum(0,center-radius),"upper":np.minimum(100,center+radius)})


def forecast(frame,method,policy,horizon=30,period=60):
    if method not in METHODS:
        raise ValueError("Unknown model")
    d=validate(frame)
    v=d.value.to_numpy(dtype=float)
    hist=issue_history(v,horizon,policy,period)
    out=at_origin(v,hist,len(v),method,horizon)
    out.insert(1,"timestamp",d.timestamp.iloc[-1]+pd.to_timedelta(out.lead,unit="min"))
    return out,{"selected":hist[2][len(v)] if method=="Adaptive" else method,
                "drift":hist[3][len(v)] if method=="Adaptive" else False}


def sustained(values,threshold,duration=3):
    run=0
    for i,v in enumerate(values):
        run=run+1 if v>=threshold else 0
        if run>=duration:
            return i-duration+2
    return None


def warning(table,current,threshold,drift=False):
    if not 0<threshold<=100 or not 0<=current<=100:
        raise ValueError("Invalid utilization or threshold")
    leads={p:sustained(table[p],threshold) for p in ("lower","point","upper")}
    status=("already at threshold" if current>=threshold else
            "review under drift" if drift else
            "lower-path crossing" if leads["lower"] is not None else
            "point crossing" if leads["point"] is not None else
            "upper-path crossing" if leads["upper"] is not None else "no sustained crossing indicated")
    return {"status":status,"drift":bool(drift),"leads":leads,"threshold":float(threshold),
            "current":float(current),"persistence":3}


def evaluate_series(frame,policy,methods=METHODS):
    d=validate(frame)
    v=d.value.to_numpy(dtype=float)
    hist=issue_history(v,HORIZON,policy)
    points,events=[],[]
    for m in methods:
        for origin in ORIGINS:
            f=at_origin(v,hist,origin,m,HORIZON)
            actual=v[origin:origin+HORIZON]
            drift=hist[3][origin] if m=="Adaptive" else False
            selected=hist[2][origin] if m=="Adaptive" else m
            points.extend({"method":m,"origin":origin,"lead":int(row.lead),"actual":float(actual[i]),
                           "point":float(row.point),"lower":float(row.lower),"upper":float(row.upper)}
                          for i,row in enumerate(f.itertuples(index=False)))
            for h in (10,20,30):
                w=warning(f.iloc[:h],v[origin-1],85.,drift)
                events.append({"method":m,"origin":origin,"horizon":h,"eligible":bool(v[origin-1]<85),
                               "actual_lead":sustained(actual[:h],85.),"drift":drift,
                               "selected":selected,**{p+"_lead":lead for p,lead in w["leads"].items()}})
    return pd.DataFrame(points),pd.DataFrame(events)


def summary(points,events):
    out=[]
    for m,g in points.groupby("method",sort=True):
        err=g.actual-g.point
        row={"method":m,"mae":float(err.abs().mean()),"rmse":float(np.sqrt((err**2).mean())),
             "coverage":float(((g.actual>=g.lower)&(g.actual<=g.upper)).mean()),
             "width":float((g.upper-g.lower).mean()),"points":len(g)}
        e=events[(events.method==m)&(events.horizon==30)]
        row["drift_origins"]=int(e.drift.sum())
        row["origins"]=len(e)
        out.append(row)
    return out


def warning_summary(events):
    out=[]
    for (m,h),g in events.groupby(["method","horizon"],sort=True):
        g=g[g.eligible]
        truth=g.actual_lead.notna()
        for path in ("point","upper","lower"):
            pred=g[path+"_lead"].notna()
            tp=int((truth&pred).sum())
            fp=int((~truth&pred).sum())
            fn=int((truth&~pred).sum())
            out.append({"method":m,"horizon":int(h),"path":path,"eligible":len(g),
                        "positives":int(truth.sum()),"tp":tp,"fp":fp,"fn":fn,
                        "precision":tp/(tp+fp) if tp+fp else None,
                        "recall":tp/(tp+fn) if tp+fn else None,
                        "crossing_mae":float((g.loc[truth&pred,path+"_lead"]-g.loc[truth&pred,"actual_lead"]).abs().mean()) if tp else None})
    return out


def select(rows):
    if len(rows)!=len(GRID) or {tuple(r["policy"]) for r in rows}!=set(GRID) or any(r["stage"]!="development" for r in rows):
        raise ValueError("Complete development grid required")
    # Penalize undercoverage (10 percentage-point MAE units per full coverage deficit).
    return min(rows,key=lambda r:(r["mae"]+10*max(0,.9-r["coverage"]),*r["policy"]))["policy"]


def bridge(config,table,current,threshold,service,impairment,reviewer,reason,drift=False):
    validate_twin(config)
    if service not in config["nodes"] or not 0<impairment<=1 or not reviewer.strip() or not reason.strip():
        raise ValueError("Explicit service, impairment and reviewer justification required")
    w=warning(table,current,threshold,drift)
    cases=[]
    for path,lead in w["leads"].items():
        lead=1 if current>=threshold else lead
        active=lead is not None and lead-1<config["horizon"]
        c=deepcopy(config)
        c["faults"]=[f for f in c["faults"] if f["service"]!=service]+[
            {"service":service,"start":lead-1 if active else 0,"severity":float(impairment) if active else 0.}]
        if not active:
            # Conditional intervention for selected service is not triggered; retain other actions.
            for p in c["plans"]:
                for a in p["actions"]:
                    if a["service"]==service:
                        a.update(delay=0,duration=0,disruption=0.,residual=1.,cost_omr=0.)
        cases.append({"path":path,"lead_minutes":lead,"crossing_in_simulation":active,"config":c,
                      "comparison":[{k:v for k,v in r.items() if k!="trace"} for r in evaluate(c)]})
    result={"schema":"nexora-risk-scenarios-v1","warning":w,"service":service,"assumed_impairment":float(impairment),
            "reviewer":reviewer.strip(),"reason":reason.strip(),"cases":cases,
            "limitations":"Three conditional paths, not probabilities or bounds on financial loss. No-crossing path disables selected-service conditional actions; other faults retained. Interventions begin after assumed onset, no preventive execution."}
    return {**result,"sha256":digest(result)}
