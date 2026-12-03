"""Bounded executive workflow; reuses frozen research engines."""
from copy import deepcopy
from datetime import datetime, timezone
from io import BytesIO, StringIO
import csv
import os
import re

import pandas as pd

from src.telemetry import generate, METRICS, validate
from src.investigation import candidate, fingerprint, append, analyze, verify, digest
from src.adaptive_forecast import forecast, warning, bridge
from src.advanced_twin import default_config, evaluate

MAX_BYTES=2_000_000
MAX_ROWS=5000
SCENARIOS=("Database saturation","CPU overload","Memory pressure","Network latency","Normal")


def local_mode():
    return os.environ.get("NEXORA_LOCAL_DATA")=="1"


def read_telemetry(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_BYTES or not raw:
        raise ValueError("Expected CSV up to 2 MB")
    try:
        reader=csv.reader(StringIO(raw.decode("utf-8-sig")),strict=True)
        header=next(reader)
        if len(header)!=len(set(header)) or set(header)!={"timestamp","service",*METRICS}:
            raise ValueError("Use exact telemetry columns only; no identifiers or extra fields")
        for i,row in enumerate(reader,1):
            if i>MAX_ROWS or len(row)!=len(header):
                raise ValueError("CSV row limit or inconsistent field count")
        f=pd.read_csv(BytesIO(raw),nrows=MAX_ROWS+1)
        if len(f)>MAX_ROWS or f.service.nunique()>20:
            raise ValueError("Limit 5,000 rows and 20 services")
        if not f.service.astype(str).map(lambda s:bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{0,39}",s))).all():
            raise ValueError("Use short pseudonymous service names")
        return validate(f)
    except (UnicodeError,StopIteration,csv.Error,pd.errors.ParserError,TypeError,OverflowError) as exc:
        raise ValueError("Invalid telemetry CSV") from exc


def demo(scenario):
    return generate(scenario=scenario).drop(columns="ground_truth")


def prepare(raw):
    from src.investigation import wide_from_long
    frame=wide_from_long(raw)
    return frame,fingerprint(frame)


def review(raw,onset,cutoff,actor,reason,decision):
    frame,sha=prepare(raw)
    if onset not in frame.time.values or cutoff not in frame.time.values or cutoff<onset:
        raise ValueError("Select observed timestamps")
    c=candidate(sha,onset,"manual")
    events=append([],c,"review",actor,reason,{"decision":decision})
    if decision=="confirmed":
        result=analyze(frame,c,cutoff)
        events=append(events,c,"investigate",actor,reason,result)
    return events


def forecast_service(raw,service,metric,cutoff,policy,threshold):
    if metric not in ("cpu","memory"):
        raise ValueError("Use CPU or memory utilization")
    subset=raw[(raw.service==service)&(raw.timestamp<=pd.to_datetime(cutoff,unit="s",utc=True))]
    f=subset[["timestamp",metric]].rename(columns={metric:"value"})
    table,info=forecast(f,"Adaptive",policy,30,60)
    current=float(f.sort_values("timestamp").value.iloc[-1])
    info={**info,"observed_service":service,"metric":metric,"as_of":int(cutoff),"policy":[policy.lookback,policy.drift_ratio]}
    return table,info,warning(table,current,threshold,info["drift"]),current


def scenario(events,service,severity,rate,budget,actor,reason,forecast_context=None):
    if not events or not verify(events) or events[-1]["action"]!="investigate":
        raise ValueError("Confirmed and recorded investigation required")
    if not actor.strip() or not reason.strip() or len(actor)>100 or len(reason)>2000:
        raise ValueError("Reviewer and rationale required")
    if actor.strip()!=events[-1]["actor"]:
        raise ValueError("Scenario reviewer must match the recorded investigation")
    c=default_config()
    if service not in ("Database","Network"):
        raise ValueError("Choose a service in the illustrative twin with intervention plans")
    if not 0<severity<=1 or not 0<=rate<=1e7 or not 0<=budget<=1e7:
        raise ValueError("Invalid scenario assumptions")
    # No unrelated fault in this workflow. Keep plans targeting this assumed service only.
    c["faults"]=[{"service":service,"start":0,"severity":severity}]
    c["streams"][0]["rate_omr_hour"]=float(rate)
    c["constraints"]["budget_omr"]=float(budget)
    for p in c["plans"]:
        p["actions"]=[a for a in p["actions"] if a["service"]==service]
    c["plans"]=[p for p in c["plans"] if p["actions"] or p["name"]=="No action"]
    labels={"Repair both":f"Repair {service}","Redistribute both":f"Redistribute {service} workload"}
    for p in c["plans"]:
        p["name"]=labels.get(p["name"],p["name"])
    if forecast_context is None:
        paths=[{"path":"reviewed onset","config":c,"comparison":[{k:v for k,v in row.items() if k!="trace"} for row in evaluate(c)]}]
        context=None
    else:
        table,info,w,current=forecast_context
        risk=bridge(c,table,current,w["threshold"],service,severity,actor,reason,info["drift"])
        paths=risk["cases"]
        context={"warning":w,"model":info,"forecast":table.drop(columns="timestamp").to_dict("records")}
    # All compared scenarios must satisfy constraints for an offered selection.
    feasible=sorted(set.intersection(*[{r["name"] for r in p["comparison"] if r["feasible"]} for p in paths]))
    result={"schema":"nexora-executive-scenario-v1","investigation_hash":events[-1]["hash"],
            "case_id":events[-1]["case_id"],"service":service,"reviewer":actor.strip(),
            "reason":reason.strip(),"forecast_context":context,"paths":paths,"feasible":feasible}
    return {**result,"sha256":digest(result)}


def valid_snapshot(s):
    try:
        return isinstance(s,dict) and s.get("sha256")==digest({k:v for k,v in s.items() if k!="sha256"})
    except (ValueError,TypeError):
        return False


def decide(events,snapshot,choice,actor,reason):
    if not events or not verify(events) or not valid_snapshot(snapshot) or snapshot["investigation_hash"]!=events[-1]["hash"]:
        raise ValueError("Investigation or scenario changed; run review again")
    if actor.strip()!=events[-1]["actor"] or actor.strip()!=snapshot["reviewer"]:
        raise ValueError("Decision reviewer must match the recorded review and scenario")
    if choice not in {*snapshot["feasible"],"Defer decision"}:
        raise ValueError("Choose a feasible plan or defer")
    if not actor.strip() or not reason.strip() or len(actor)>100 or len(reason)>2000:
        raise ValueError("Reviewer and rationale required")
    data={"schema":"nexora-product-decision-v1","recorded_at":datetime.now(timezone.utc).isoformat(),
          "decision":choice,"reviewer":actor.strip(),"reason":reason.strip(),"scenario":deepcopy(snapshot),
          "investigation":deepcopy(events[-1]["payload"]),"audit":deepcopy(events)}
    return {**data,"sha256":digest(data)}


def comparison(snapshot):
    return pd.DataFrame([{"Path":p["path"],"Plan":r["name"],"Total OMR":round(r["total_omr"],3),
                          "Avoided OMR":round(r["net_avoided_omr"],3),"Feasible":"Yes" if r["feasible"] else "No",
                          "Violations":"; ".join(r["violations"])}
                         for p in snapshot["paths"] for r in p["comparison"]])
