"""Deterministic dependency what-if model. All inputs are assumptions, not predictions."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from itertools import product
import math

from src.investigation import digest, verify

MODEL="dependency-max-path-v1"
NODES=("API Gateway","Application","Authentication","Database","Payment","Network","Storage","Backup")
# Caller depends on dependency. Weights are fictional propagation fractions.
EDGES=(("API Gateway","Application",.9),("API Gateway","Authentication",.6),
       ("API Gateway","Network",.8),("Application","Database",.9),
       ("Application","Payment",.7),("Database","Storage",.8),("Storage","Backup",.2))


@dataclass(frozen=True)
class Intervention:
    name: str
    delay_minutes: int
    disruption_minutes: int
    disruption_fraction: float
    residual_fraction: float
    direct_cost_omr: float


DEFAULTS=(
    Intervention("No action",0,0,0,1,0),
    Intervention("Increase resources",10,0,0,.25,120),
    Intervention("Restart service",5,8,1,.15,35),
    Intervention("Redistribute workload",15,0,0,.4,65),
)


def fraction(x):
    if not math.isfinite(x) or not 0<=x<=1:
        raise ValueError("Fractions must be finite and between zero and one")
    return float(x)


def money(x):
    if not math.isfinite(x) or not 0<=x<=1e9:
        raise ValueError("Cost/rate must be finite and between 0 and 1 billion OMR")
    return float(x)


def minutes(x, low=0, high=1440):
    if isinstance(x,bool) or not math.isfinite(x) or int(x)!=x or not low<=x<=high:
        raise ValueError("Invalid integer minute duration")
    return int(x)


def topology(nodes, edges):
    """Validate DAG and produce dependency-first traversal; reject duplicate edges."""
    nodes=tuple(nodes)
    if not nodes or len(set(nodes))!=len(nodes) or any(not isinstance(n,str) or not n.strip() for n in nodes):
        raise ValueError("Unique nonempty service names required")
    if set(nodes)&{"minute","root_impairment","exposure_omr"}:
        raise ValueError("Service name conflicts with reserved trace column")
    links={n:[] for n in nodes}
    seen=set()
    for caller,dep,weight in edges:
        if caller not in links or dep not in links or caller==dep or (caller,dep) in seen:
            raise ValueError("Invalid or duplicate dependency edge")
        seen.add((caller,dep))
        links[caller].append((dep,fraction(weight)))
    order=[]
    active=set()
    finished=set()
    def visit(n):
        if n in active:
            raise ValueError("Dependency cycles are not supported")
        if n in finished:
            return
        active.add(n)
        for dep,_ in links[n]:
            visit(dep)
        active.remove(n)
        finished.add(n)
        order.append(n)
    for n in nodes:
        visit(n)
    return order,links


def propagate(nodes,edges,direct):
    order,links=topology(nodes,edges)
    if set(direct)-set(nodes):
        raise ValueError("Unknown impaired service")
    impact={}
    for n in order:
        impact[n]=max([fraction(direct.get(n,0))]+[impact[d]*w for d,w in links[n]])
    return impact


def simulate(nodes,edges,root,severity,horizon,streams,option):
    """One-minute intervals, constant assumed impairment until intervention completes.

    Stream rates must represent distinct contribution-at-risk flows, not gross revenue.
    Each stream maps to exactly one endpoint and is counted once per interval.
    """
    nodes,edges=tuple(nodes),tuple(edges)
    topology(nodes,edges)
    if root not in nodes:
        raise ValueError("Unknown assumed fault service")
    severity=fraction(severity)
    horizon=minutes(horizon,1)
    if not option.name.strip():
        raise ValueError("Intervention name required")
    delay=minutes(option.delay_minutes)
    disruption=minutes(option.disruption_minutes)
    residual=fraction(option.residual_fraction)
    extra=fraction(option.disruption_fraction)
    cost=money(option.direct_cost_omr)
    if not streams:
        raise ValueError("At least one distinct business stream required")
    names=set()
    for name,endpoint,rate in streams:
        if not isinstance(name,str) or not name.strip() or name in names or endpoint not in nodes:
            raise ValueError("Unique stream names and known endpoint required")
        names.add(name)
        money(rate)
    # The max-path rule is homogeneous for a single nonnegative source.
    propagation=propagate(nodes,edges,{root:1.})
    total={n:0. for n in nodes}
    exposure=0.
    trace=[]
    for t in range(horizon):
        if t<delay:
            direct=severity
        elif t<delay+disruption:
            direct=max(severity,extra)
        else:
            direct=severity*residual
        impacts={n:direct*w for n,w in propagation.items()}
        at_risk=sum(impacts[endpoint]*rate/60 for _,endpoint,rate in streams)
        exposure+=at_risk
        for n,v in impacts.items():
            total[n]+=v
        trace.append({"minute":t,"root_impairment":direct,"exposure_omr":at_risk,**impacts})
    return {"name":option.name,"exposure_omr":exposure,"direct_cost_omr":cost,
            "total_omr":exposure+cost,"service_equivalent_minutes":total,
            "peak_impairment":max(max(row[n] for n in nodes) for row in trace),
            "trace":trace,"completion_within_horizon":delay+disruption<horizon}


def compare(nodes,edges,root,severity,horizon,streams,options):
    if not options or len({o.name for o in options})!=len(options):
        raise ValueError("Unique interventions required")
    baseline=[o for o in options if o.name=="No action"]
    if baseline!=[DEFAULTS[0]]:
        raise ValueError("Include unchanged No action reference")
    results=[simulate(nodes,edges,root,severity,horizon,streams,o) for o in options]
    ref=next(r["total_omr"] for r in results if r["name"]=="No action")
    for row in results:
        row["net_avoided_omr"]=ref-row["total_omr"]
    return results


def sensitivity(nodes,edges,root,severity,horizon,streams,options,spread=.25):
    """Equal-weight scenario grid, not probabilities or confidence intervals."""
    spread=fraction(spread)
    rows=[]
    for rate_factor,effect_factor,delay_factor in product((1-spread,1.,1+spread),repeat=3):
        adjusted=[Intervention(o.name, min(1440,math.ceil(o.delay_minutes*delay_factor)),
                    o.disruption_minutes,o.disruption_fraction,
                    min(1.,max(0.,1-(1-o.residual_fraction)*effect_factor)),o.direct_cost_omr)
                  if o.name!="No action" else o for o in options]
        rates=[(n,s,min(1e9,r*rate_factor)) for n,s,r in streams]
        result=compare(nodes,edges,root,severity,horizon,rates,adjusted)
        best=min(r["total_omr"] for r in result)
        for r in result:
            rows.append({"name":r["name"],"rate_factor":rate_factor,"effect_factor":effect_factor,
                         "delay_factor":delay_factor,"total_omr":r["total_omr"],
                         "regret_omr":r["total_omr"]-best,
                         "lowest_cost":math.isclose(r["total_omr"],best,abs_tol=1e-9,rel_tol=0)})
    summary=[]
    for o in options:
        group=[r for r in rows if r["name"]==o.name]
        summary.append({"name":o.name,"min_omr":min(r["total_omr"] for r in group),
                        "max_omr":max(r["total_omr"] for r in group),
                        "worst_regret_omr":max(r["regret_omr"] for r in group),
                        "lowest_cost_scenarios":sum(r["lowest_cost"] for r in group),
                        "scenarios":len(group)})
    return summary,rows


def investigation_links(events):
    """Only intact audit records with a recorded investigation may be referenced."""
    if not verify(events):
        raise ValueError("Investigation audit is inconsistent")
    return {e["hash"]:{"case_id":e["case_id"],"event_hash":e["hash"],
                       "ranking":e["payload"]["ranking"],"outcome":e["payload"]["outcome"],
                       "as_of":e["payload"]["as_of"],"source_sha256":e["payload"]["source_sha256"]}
            for e in events if e["action"]=="investigate"}


def decision_record(nodes,edges,root,severity,horizon,streams,options,spread,selected,actor,reason,events,link_hash=None):
    """Recompute decision evidence from inputs; never dispatch an intervention."""
    actor,reason=actor.strip(),reason.strip()
    if not actor or not reason or len(actor)>100 or len(reason)>2000:
        raise ValueError("Reviewer and rationale required")
    links=investigation_links(events)
    if link_hash is not None and link_hash not in links:
        raise ValueError("Unknown investigation reference")
    results=compare(nodes,edges,root,severity,horizon,streams,options)
    if selected not in {o.name for o in options}|{"Defer decision"}:
        raise ValueError("Unknown decision")
    summary,_=sensitivity(nodes,edges,root,severity,horizon,streams,options,spread)
    record={"schema":"nexora-decision-v1","model":MODEL,"recorded_at_utc":datetime.now(timezone.utc).isoformat(),
            "actor":actor,"reason":reason,"selected":selected,"investigation":links.get(link_hash),
            "assumptions":{"nodes":list(nodes),"edges":[list(e) for e in edges],"root":root,"severity":severity,
                           "horizon_minutes":horizon,"streams":[list(s) for s in streams],
                           "options":[asdict(o) for o in options],"spread":spread},
            "comparison":[{k:v for k,v in row.items() if k!="trace"} for row in results],"sensitivity":summary,
            "limitations":"Illustrative assumptions; no real intervention, verified causal topology, forecast, or authenticated audit."}
    return {**record,"sha256":digest(record)}
