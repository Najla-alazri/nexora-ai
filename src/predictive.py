"""Past-only utilization forecasts, empirical uncertainty and threshold warnings."""
from copy import deepcopy
import math

import numpy as np
import pandas as pd

from src.advanced_twin import evaluate, validate as validate_twin

METHODS=("Last value","Linear trend","Damped local trend")
WINDOW=60
CALIBRATION=80
MIN_ERRORS=20
ALPHA=.1
REGIMES=("Stable","Rising demand","Seasonal","Sudden jump","Trend reversal")
SEEDS=tuple(range(1000,1010))
ORIGINS=tuple(range(240,391,10))
HORIZON=30


def validate(frame):
    if not isinstance(frame,pd.DataFrame) or not frame.columns.is_unique or not {"timestamp","value"}.issubset(frame.columns):
        raise ValueError("Expected timestamp and value columns")
    if not 1<=len(frame)<=20000:
        raise ValueError("Expected 1–20,000 observations")
    out=frame[["timestamp","value"]].copy()
    out["timestamp"]=pd.to_datetime(out.timestamp,utc=True,errors="raise")
    out["value"]=pd.to_numeric(out.value,errors="raise")
    if out.timestamp.isna().any() or out.timestamp.duplicated().any():
        raise ValueError("Missing or duplicate timestamps")
    out=out.sort_values("timestamp").reset_index(drop=True)
    times=out.timestamp.to_numpy(dtype="datetime64[ns]")
    if not np.all(np.diff(times)==np.timedelta64(1,"m")):
        raise ValueError("Require contiguous one-minute samples; gaps are not imputed")
    if not np.isfinite(out.value).all() or not out.value.between(0,100).all():
        raise ValueError("Utilization must be finite, 0–100 percent")
    return out


def synthetic(regime="Rising demand",seed=42,n=450):
    if regime not in REGIMES or n<1:
        raise ValueError("Unknown regime or length")
    t=np.arange(n,dtype=float)
    rng=np.random.default_rng(seed)
    if regime=="Stable":
        y=55+np.zeros(n)
    elif regime=="Rising demand":
        y=25+.17*t
    elif regime=="Seasonal":
        y=65+17*np.sin(2*np.pi*t/60)
    elif regime=="Sudden jump":
        y=45+40*(t>=300)
    else:
        y=30+.19*t-.40*np.maximum(t-300,0)
    y=np.clip(y+rng.normal(0,1.8,n),0,100)
    return pd.DataFrame({"timestamp":pd.date_range("2026-01-01",periods=n,freq="min",tz="UTC"),"value":y})


def _point(history,method,horizon):
    if method not in METHODS or not 1<=horizon<=60 or len(history)<WINDOW:
        raise ValueError("Unsupported method, horizon or insufficient history")
    y=np.asarray(history[-WINDOW:],dtype=float)
    steps=np.arange(1,horizon+1,dtype=float)
    if method=="Last value":
        pred=np.full(horizon,y[-1])
    else:
        x=np.arange(WINDOW,dtype=float)
        slope=np.dot(x-x.mean(),y-y.mean())/np.sum((x-x.mean())**2)
        level=y.mean()+slope*(x[-1]-x.mean())
        increments=steps if method=="Linear trend" else np.cumsum(.95**steps)
        pred=level+slope*increments
    return np.clip(pred,0,100)


def _forecast(values,method,horizon):
    """Only input prefix; calibration error at lead h must already be observable."""
    n=len(values)
    if n<WINDOW+horizon+MIN_ERRORS-1:
        raise ValueError("Insufficient history for horizon-specific uncertainty")
    point=_point(values,method,horizon)
    # Origin is number of already observed rows. Target index = origin+h-1.
    # Use last 80 matured residuals per lead, never unobserved outcomes.
    errors=[]
    for origin in range(max(WINDOW,n-horizon-CALIBRATION+1),n):
        pred=_point(values[:origin],method,horizon)
        observed=min(horizon,n-origin)
        errors.append((origin,np.abs(values[origin:origin+observed]-pred[:observed])))
    widths=[]
    counts=[]
    for h in range(1,horizon+1):
        e=[float(err[h-1]) for _,err in errors if len(err)>=h][-CALIBRATION:]
        if len(e)<MIN_ERRORS:
            raise ValueError("Insufficient matured residuals")
        rank=min(len(e),math.ceil((len(e)+1)*(1-ALPHA)))
        widths.append(sorted(e)[rank-1])
        counts.append(len(e))
    return pd.DataFrame({"lead":np.arange(1,horizon+1),"point":point,
                         "lower":np.maximum(0,point-widths),"upper":np.minimum(100,point+widths),
                         "calibration_count":counts})


def forecast(frame,method,horizon=30):
    if type(horizon) is not int or not 1<=horizon<=60:
        raise ValueError("Horizon must be 1–60 minutes")
    data=validate(frame)
    table=_forecast(data.value.to_numpy(dtype=float),method,horizon)
    table.insert(1,"timestamp",data.timestamp.iloc[-1]+pd.to_timedelta(table.lead,unit="min"))
    return table


def warning(table,current,threshold):
    if not math.isfinite(threshold) or not 0<threshold<=100 or not math.isfinite(current) or not 0<=current<=100:
        raise ValueError("Invalid threshold or current value")
    def first(col):
        selected=table.loc[table[col]>=threshold,"lead"]
        return int(selected.iloc[0]) if len(selected) else None
    central,possible,lower=first("point"),first("upper"),first("lower")
    status=("already at threshold" if current>=threshold else
            "point crossing" if central is not None else
            "upper-bound crossing" if possible is not None else "no crossing indicated")
    return {"status":status,"point_lead":central,"upper_lead":possible,"lower_lead":lower,
            "threshold":float(threshold),"current":float(current)}


def walk_forward(frame,method,origins=ORIGINS,horizon=HORIZON,threshold=85.):
    data=validate(frame)
    values=data.value.to_numpy(dtype=float)
    rows=[]
    alerts=[]
    if len(set(origins))!=len(origins):
        raise ValueError("Duplicate origins")
    for origin in origins:
        if type(origin) is not int or origin+horizon>len(values):
            raise ValueError("Origin outside evaluation bounds")
        pred=_forecast(values[:origin],method,horizon)
        actual=values[origin:origin+horizon]
        w=warning(pred,values[origin-1],threshold)
        actual_hit=np.flatnonzero(actual>=threshold)
        alerts.append({"origin":origin,"eligible":bool(values[origin-1]<threshold),
                       "actual_crossing":bool(len(actual_hit)),"actual_lead":int(actual_hit[0]+1) if len(actual_hit) else None,
                       "point_alert":w["point_lead"] is not None,"upper_alert":w["upper_lead"] is not None,
                       "point_lead":w["point_lead"],"upper_lead":w["upper_lead"]})
        for i,row in enumerate(pred.itertuples(index=False)):
            rows.append({"origin":origin,"lead":i+1,"actual":float(actual[i]),
                         "point":float(row.point),"lower":float(row.lower),"upper":float(row.upper)})
    return pd.DataFrame(rows),pd.DataFrame(alerts)


def summarize(rows,alerts):
    error=rows.actual-rows.point
    eligible=alerts[alerts.eligible]
    out={"forecast_points":len(rows),"origins":len(alerts),"eligible_origins":len(eligible),
         "mae":float(error.abs().mean()),"rmse":float(np.sqrt((error**2).mean())),
         "coverage":float(((rows.actual>=rows.lower)&(rows.actual<=rows.upper)).mean()),
         "mean_interval_width":float((rows.upper-rows.lower).mean()),
         "actual_crossing_origins":int(eligible.actual_crossing.sum())}
    for mode in ("point","upper"):
        predicted=eligible[mode+"_alert"]
        truth=eligible.actual_crossing
        tp=int((predicted&truth).sum())
        fp=int((predicted&~truth).sum())
        fn=int((~predicted&truth).sum())
        out.update({mode+"_tp":tp,mode+"_fp":fp,mode+"_fn":fn,
                    mode+"_precision":tp/(tp+fp) if tp+fp else None,
                    mode+"_recall":tp/(tp+fn) if tp+fn else None})
        matched=eligible[predicted&truth]
        out[mode+"_crossing_mae_minutes"]=float((matched[mode+"_lead"]-matched.actual_lead).abs().mean()) if len(matched) else None
    return out


def scenario_bridge(config,table,current,threshold,service,impairment,mode,reviewer,reason):
    """Convert a reviewed warning into an explicitly assumed fault, never infer loss."""
    validate_twin(config)
    if mode not in ("point","upper","lower") or not reviewer.strip() or not reason.strip():
        raise ValueError("Choose evidence bound, reviewer and justification")
    if service not in config["nodes"] or not math.isfinite(impairment) or not 0<impairment<=1:
        raise ValueError("Choose known service and explicit positive impairment")
    result=warning(table,current,threshold)
    lead=result[mode+"_lead"]
    if result["status"]=="already at threshold":
        lead=1
    if lead is None:
        raise ValueError("No crossing indicated on selected forecast path")
    onset=lead-1
    if onset>=config["horizon"]:
        raise ValueError("Crossing outside simulation horizon")
    c=deepcopy(config)
    # Replace the selected service's existing assumption; retain other faults.
    c["faults"]=[f for f in c["faults"] if f["service"]!=service]+[
        {"service":service,"start":onset,"severity":float(impairment)}]
    validate_twin(c)
    return {"config":c,"warning":result,"path":mode,"lead_minutes":lead,
            "reviewer":reviewer.strip(),"reason":reason.strip(),
            "assumed_impairment":float(impairment),
            "comparison":[{k:v for k,v in r.items() if k!="trace"} for r in evaluate(c)],
            "limitations":"Scenario minute 0 is next minute; persistent assumed impairment is not forecast utilization or failure probability."}
