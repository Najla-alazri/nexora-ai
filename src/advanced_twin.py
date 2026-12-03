"""Deterministic multi-fault scenario evaluation; no causal or forecast claims."""
from copy import deepcopy
from datetime import datetime, timezone
from itertools import product
import math

from src.digital_twin import topology, fraction, money, minutes
from src.investigation import digest

MODEL = "multi-fault-max-path-v1"
OBJECTIVES = ("total_omr", "worst_endpoint_minutes", "peak_endpoint_impairment")
EPS = 1e-9
LIMITATIONS = (
    "Illustrative scenario assumptions, not measured loss, causal topology or forecast.",
    "Max-path overlap rule can underestimate independent compound failures; no queueing or feedback cycles.",
    "Business streams must be economically non-overlapping; unique names alone cannot verify that.",
    "No probabilities, automatic remediation, authenticated approval or durable audit."
)


def default_config():
    return {
        "nodes": ["Gateway", "Application", "Database", "Network"],
        "edges": [["Gateway", "Application", .9], ["Application", "Database", .9],
                  ["Gateway", "Network", .8]],
        "horizon": 120,
        "faults": [{"service": "Database", "start": 0, "severity": .6},
                   {"service": "Network", "start": 20, "severity": .3}],
        "streams": [{"name": "Online sales contribution", "endpoint": "Gateway", "rate_omr_hour": 600.}],
        "plans": [
            {"name": "No action", "actions": []},
            {"name": "Restart database", "actions": [
                {"service": "Database", "delay": 5, "duration": 8, "disruption": 1.,
                 "residual": .15, "cost_omr": 35.}]},
            {"name": "Repair both", "actions": [
                {"service": "Database", "delay": 10, "duration": 0, "disruption": 0.,
                 "residual": .25, "cost_omr": 120.},
                {"service": "Network", "delay": 5, "duration": 0, "disruption": 0.,
                 "residual": .2, "cost_omr": 45.}]},
            {"name": "Redistribute both", "actions": [
                {"service": "Database", "delay": 15, "duration": 0, "disruption": 0.,
                 "residual": .4, "cost_omr": 65.},
                {"service": "Network", "delay": 15, "duration": 0, "disruption": 0.,
                 "residual": .4, "cost_omr": 40.}]}
        ],
        "constraints": {"budget_omr": 200., "max_endpoint_minutes": 45.,
                        "max_severe_minutes": 30, "severe_threshold": .5,
                        "completion_deadline": 90}
    }


def _shape(obj, keys):
    if not isinstance(obj,dict) or set(obj)!=set(keys):
        raise ValueError("Unexpected or missing configuration fields")


def _number(x):
    if type(x) not in (int,float) or not math.isfinite(x):
        raise ValueError("Expected a finite number")
    return x


def _integer(x):
    if type(x) is not int:
        raise ValueError("Expected integer minutes")
    return x


def _validate(c):
    _shape(c,("nodes","edges","horizon","faults","streams","plans","constraints"))
    _integer(c["horizon"])
    for key in ("edges","faults","streams","plans"):
        if not isinstance(c[key],list):
            raise ValueError("Expected configuration list: "+key)
    for e in c["edges"]:
        if not isinstance(e,list) or len(e)!=3 or not all(isinstance(v,str) for v in e[:2]):
            raise ValueError("Expected [caller, dependency, weight]")
        _number(e[2])
    for f in c["faults"]:
        _shape(f,("service","start","severity"))
        _integer(f["start"])
        _number(f["severity"])
    for s in c["streams"]:
        _shape(s,("name","endpoint","rate_omr_hour"))
        _number(s["rate_omr_hour"])
    for p in c["plans"]:
        _shape(p,("name","actions"))
        if not isinstance(p["actions"],list):
            raise ValueError("Expected actions list")
        for a in p["actions"]:
            _shape(a,("service","delay","duration","disruption","residual","cost_omr"))
            _integer(a["delay"])
            _integer(a["duration"])
            for key in ("disruption","residual","cost_omr"):
                _number(a[key])
    _shape(c["constraints"],("budget_omr","max_endpoint_minutes","max_severe_minutes","severe_threshold","completion_deadline"))
    for key in ("budget_omr","max_endpoint_minutes","severe_threshold"):
        _number(c["constraints"][key])
    for key in ("max_severe_minutes","completion_deadline"):
        _integer(c["constraints"][key])
    nodes, edges = c["nodes"], c["edges"]
    if not isinstance(nodes,list) or not isinstance(edges,list) or not 1<=len(nodes)<=40 or len(edges)>200:
        raise ValueError("Use 1–40 services and at most 200 edges")
    if any(not isinstance(n,str) or not n.strip() or len(n)>80 for n in nodes):
        raise ValueError("Invalid service name")
    if set(nodes)&{"minute","exposure_omr","peak_endpoint_impairment"}:
        raise ValueError("Reserved service name")
    order, links = topology(nodes, edges)
    h = minutes(c["horizon"],1,240)
    faults = c["faults"]
    if not 1<=len(faults)<=len(nodes):
        raise ValueError("At least one fault; at most one per service")
    sources = [f["service"] for f in faults]
    if len(set(sources))!=len(sources) or set(sources)-set(nodes):
        raise ValueError("Fault services must be unique known services")
    for f in faults:
        minutes(f["start"],0,h-1)
        fraction(f["severity"])
    streams=c["streams"]
    if not 1<=len(streams)<=20:
        raise ValueError("Use 1–20 distinct business streams")
    names=set()
    for s in streams:
        n=s["name"]
        if not isinstance(n,str) or not n.strip() or n in names or s["endpoint"] not in nodes:
            raise ValueError("Invalid or duplicate stream")
        names.add(n)
        money(s["rate_omr_hour"])
    plans=c["plans"]
    if not 2<=len(plans)<=12:
        raise ValueError("Use 2–12 plans, including No action")
    names=set()
    for p in plans:
        n=p["name"]
        if not isinstance(n,str) or not n.strip() or n in names or n=="Defer decision":
            raise ValueError("Invalid or duplicate plan name")
        names.add(n)
        targets=[a["service"] for a in p["actions"]]
        if len(set(targets))!=len(targets) or set(targets)-set(sources):
            raise ValueError("Each action targets a distinct assumed fault service")
        if (n=="No action") != (not targets):
            raise ValueError("Only No action may have no interventions")
        for a in p["actions"]:
            minutes(a["delay"])
            minutes(a["duration"])
            fraction(a["disruption"])
            fraction(a["residual"])
            money(a["cost_omr"])
    if "No action" not in names:
        raise ValueError("Missing No action reference")
    k=c["constraints"]
    money(k["budget_omr"])
    if not math.isfinite(k["max_endpoint_minutes"]) or not 0<=k["max_endpoint_minutes"]<=h:
        raise ValueError("Invalid endpoint impairment-minute constraint")
    minutes(k["max_severe_minutes"],0,h)
    fraction(k["severe_threshold"])
    minutes(k["completion_deadline"],0,h)
    return order, links


def validate(c):
    """Fail clearly on invalid configuration rather than silently coercing it."""
    try:
        return _validate(c)
    except (KeyError,TypeError,IndexError,OverflowError) as exc:
        raise ValueError("Malformed scenario configuration: "+str(exc)) from exc


def evaluate(c):
    order,links=validate(c)
    h=c["horizon"]
    k=c["constraints"]
    endpoints=sorted({s["endpoint"] for s in c["streams"]})
    results=[]
    for p in c["plans"]:
        actions={a["service"]:a for a in p["actions"]}
        total={n:0. for n in c["nodes"]}
        exposure=0.
        severe=0
        peak=0.
        trace=[]
        completion=[]
        for f in c["faults"]:
            if f["service"] in actions:
                a=actions[f["service"]]
                completion.append(f["start"]+a["delay"]+a["duration"])
        for t in range(h):
            direct={}
            for f in c["faults"]:
                n=f["service"]
                if t<f["start"]:
                    continue
                s=f["severity"]
                a=actions.get(n)
                elapsed=t-f["start"]
                if a and elapsed>=a["delay"]:
                    s=max(s,a["disruption"]) if elapsed<a["delay"]+a["duration"] else s*a["residual"]
                direct[n]=s
            impact={}
            for n in order:
                impact[n]=max([direct.get(n,0.)]+[impact[d]*w for d,w in links[n]])
                total[n]+=impact[n]
            loss=sum(impact[s["endpoint"]]*s["rate_omr_hour"]/60 for s in c["streams"])
            exposure+=loss
            endpoint_peak=max(impact[n] for n in endpoints)
            peak=max(peak,endpoint_peak)
            severe+=int(endpoint_peak>k["severe_threshold"])
            trace.append({"minute":t,"exposure_omr":loss,**impact})
        direct_cost=sum(a["cost_omr"] for a in actions.values())
        worst=max(total[n] for n in endpoints)
        completion_at=max(completion,default=0)
        violations=[]
        if direct_cost>k["budget_omr"]+EPS:
            violations.append("Intervention budget exceeded")
        if worst>k["max_endpoint_minutes"]+EPS:
            violations.append("Endpoint equivalent impairment minutes exceeded")
        if severe>k["max_severe_minutes"]:
            violations.append("Severe endpoint minutes exceeded")
        if completion_at>k["completion_deadline"]:
            violations.append("Intervention completion deadline exceeded")
        results.append({"name":p["name"],"exposure_omr":exposure,"direct_cost_omr":direct_cost,
                        "total_omr":exposure+direct_cost,"worst_endpoint_minutes":worst,
                        "peak_endpoint_impairment":peak,"severe_minutes":severe,
                        "completion_minute":completion_at,"feasible":not violations,
                        "violations":violations,"service_minutes":total,"trace":trace})
    ref=next(r for r in results if r["name"]=="No action")
    for r in results:
        avoided=ref["exposure_omr"]-r["exposure_omr"]
        r["net_avoided_omr"]=avoided-r["direct_cost_omr"]
        r["break_even_intervention_cost_omr"]=avoided
        # Scale ALL contribution rates together; only meaningful for positive exposure reduction.
        r["break_even_rate_multiplier"]=r["direct_cost_omr"]/avoided if avoided>EPS else None
        r["break_even_status"]="positive exposure reduction" if avoided>EPS else (
            "equal exposure" if abs(avoided)<=EPS else "increased exposure")
    feasible=[r for r in results if r["feasible"]]
    for r in results:
        r["pareto"]=r["feasible"] and not any(
            all(q[k]<=r[k]+EPS for k in OBJECTIVES) and any(q[k]<r[k]-EPS for k in OBJECTIVES)
            for q in feasible)
    return results


def sensitivity(c,spread=.25):
    validate(c)
    spread=fraction(spread)
    if spread>0.5:
        raise ValueError("Sensitivity spread must be at most 50%")
    rows=[]
    for rate,effect,delay in product((1-spread,1.,1+spread),repeat=3):
        variant=deepcopy(c)
        for s in variant["streams"]:
            s["rate_omr_hour"]=min(1e9,s["rate_omr_hour"]*rate)
        for p in variant["plans"]:
            for a in p["actions"]:
                a["residual"]=max(0.,min(1.,1-(1-a["residual"])*effect))
                a["delay"]=min(1440,math.ceil(a["delay"]*delay))
        result=evaluate(variant)
        feasible=[r["total_omr"] for r in result if r["feasible"]]
        best=min(feasible) if feasible else None
        for r in result:
            rows.append({"name":r["name"],"rate_factor":rate,"effect_factor":effect,"delay_factor":delay,
                         "total_omr":r["total_omr"],"feasible":r["feasible"],"pareto":r["pareto"],
                         "feasible_regret_omr":r["total_omr"]-best if r["feasible"] else None})
    summary=[]
    for p in c["plans"]:
        group=[r for r in rows if r["name"]==p["name"]]
        regrets=[r["feasible_regret_omr"] for r in group if r["feasible_regret_omr"] is not None]
        summary.append({"name":p["name"],"min_omr":min(r["total_omr"] for r in group),
                        "max_omr":max(r["total_omr"] for r in group),
                        "feasible_scenarios":sum(r["feasible"] for r in group),
                        "pareto_scenarios":sum(r["pareto"] for r in group),
                        "worst_feasible_regret_omr":max(regrets) if regrets else None,"scenarios":len(group)})
    return summary, rows


def record(c,spread,selected,reviewer,reason):
    reviewer,reason=reviewer.strip(),reason.strip()
    if not reviewer or not reason or len(reviewer)>100 or len(reason)>2000:
        raise ValueError("Reviewer and rationale required")
    rows=evaluate(c)
    allowed={r["name"] for r in rows if r["feasible"]}|{"Defer decision"}
    if selected not in allowed:
        raise ValueError("Select a feasible option or defer")
    summary,_=sensitivity(c,spread)
    result={"schema":"nexora-executive-decision-v1","model":MODEL,
            "recorded_at_utc":datetime.now(timezone.utc).isoformat(),"reviewer":reviewer,
            "reason":reason,"selected":selected,"assumptions":deepcopy(c),"spread":spread,
            "comparison":[{k:v for k,v in r.items() if k!="trace"} for r in rows],
            "sensitivity":summary,"limitations":list(LIMITATIONS)}
    return {**result,"sha256":digest(result)}


def executive_report(recorded):
    """Plain-text report derived only from the recorded decision snapshot."""
    import json
    lines=["NEXORA AI | Executive Decision Report","RESEARCH SCENARIO — NOT ACTUAL FINANCIAL LOSS",
           f"Recorded UTC: {recorded['recorded_at_utc']}",f"Reviewer: {recorded['reviewer']}",
           f"Decision: {recorded['selected']}",f"Rationale: {recorded['reason']}",
           f"Model: {recorded['model']}","",
           "OPTION COMPARISON (OMR)"]
    for r in recorded["comparison"]:
        lines.append(f"{r['name']}: exposure {r['exposure_omr']:.3f}; intervention {r['direct_cost_omr']:.3f}; "
                     f"total {r['total_omr']:.3f}; net avoided {r['net_avoided_omr']:.3f}; "
                     f"endpoint equivalent minutes {r['worst_endpoint_minutes']:.2f}; "
                     f"peak {r['peak_endpoint_impairment']:.1%}; severe minutes {r['severe_minutes']}; "
                     f"feasible {r['feasible']}; Pareto {r['pareto']}; violations: {', '.join(r['violations']) or 'none'}")
        lines.append(f"  Break-even intervention cost {r['break_even_intervention_cost_omr']:.3f}; "
                     f"rate multiplier {r['break_even_rate_multiplier']}; {r['break_even_status']}")
    lines+=["","SENSITIVITY (scenario counts, not probabilities)",json.dumps(recorded["sensitivity"],indent=2),
            "","FULL ASSUMPTIONS",json.dumps(recorded["assumptions"],indent=2),
            f"Sensitivity spread: {recorded['spread']:.0%}","","LIMITATIONS",*recorded["limitations"],
            f"Record SHA-256: {recorded['sha256']}"]
    return "\n".join(lines)+"\n"


def topology_positions(c):
    """Dependency-first layers; deterministic, independent of fault scores."""
    order,links=validate(c)
    depth={}
    for n in order:
        depth[n]=max((depth[d]+1 for d,_ in links[n]),default=0)
    positions={}
    for layer in sorted(set(depth.values())):
        members=sorted(n for n in depth if depth[n]==layer)
        for i,n in enumerate(members):
            positions[n]=(i-(len(members)-1)/2,layer)
    return positions


def verify_record(snapshot):
    if not isinstance(snapshot,dict) or snapshot.get("schema")!="nexora-executive-decision-v1":
        return False
    try:
        return snapshot.get("sha256")==digest({k:v for k,v in snapshot.items() if k!="sha256"})
    except (ValueError,TypeError):
        return False
