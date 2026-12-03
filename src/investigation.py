"""Human-confirmed investigations and session-local, hash-chained audit records."""
from datetime import datetime, timezone
import hashlib
import json
from uuid import uuid4

from src.benchmark import validate_metrics
from src.rca import investigate

POLICY = "human-rca-v1"
GENESIS = "0" * 64
TRANSITIONS = {
    "review": {None, "deferred"},
    "investigate": {"confirmed", "investigated"},
    "disposition": {"investigated"},
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def fingerprint(frame):
    values = validate_metrics(frame).sort_index(axis=1)
    # Canonical sorted wide representation; labels and filenames are not identity.
    return hashlib.sha256(values.to_csv(float_format="%.17g", lineterminator="\n").encode()).hexdigest()


def wide_from_long(frame):
    from src.telemetry import validate, METRICS
    raw = validate(frame)
    if raw.service.str.contains("_", regex=False).any():
        raise ValueError("Service names must not contain underscores for wide RCA")
    wide = raw.pivot(index="timestamp", columns="service", values=METRICS)
    wide.columns = [f"{service}_{metric}" for metric,service in wide.columns]
    wide.insert(0,"time",wide.index.map(lambda t:int(t.timestamp())))
    return wide.reset_index(drop=True)


def candidate(source_hash, onset, origin, service=None):
    if origin not in {"manual", "monitoring flag"}:
        raise ValueError("Invalid candidate origin")
    if len(source_hash)!=64 or any(c not in "0123456789abcdef" for c in source_hash):
        raise ValueError("Invalid source fingerprint")
    return {"id":uuid4().hex, "source_sha256":source_hash,"onset":int(onset),
            "origin":origin,"service":service}


def verify(events):
    """Detect accidental edits/reordering in this export; no external trust anchor."""
    prev=GENESIS
    for i,event in enumerate(events,1):
        if event.get("sequence")!=i or event.get("previous_hash")!=prev:
            return False
        try:
            expected=digest({k:v for k,v in event.items() if k!="hash"})
        except (ValueError,TypeError):
            return False
        if event.get("hash")!=expected:
            return False
        prev=expected
    return True


def status(events, case_id):
    result=None
    for event in events:
        if event["case_id"]==case_id:
            result=event["status"]
    return result


def append(events, case, action, actor, reason, payload):
    """Return new event list. No in-place mutation; reject invalid lifecycle transitions."""
    if not verify(events):
        raise ValueError("Audit integrity check failed")
    actor,reason=actor.strip(),reason.strip()
    if not actor or not reason or len(actor)>100 or len(reason)>2000:
        raise ValueError("Actor and reason required (100/2000 character limits)")
    prior=status(events,case["id"])
    if action not in TRANSITIONS or prior not in TRANSITIONS[action]:
        raise ValueError("Invalid investigation transition")
    previous=[e for e in events if e["case_id"]==case["id"]]
    if any(e["candidate"]!=case for e in previous):
        raise ValueError("Candidate identity cannot change")
    if action=="review":
        new=payload.get("decision")
        if new not in {"confirmed","dismissed","deferred"}:
            raise ValueError("Invalid review decision")
    elif action=="investigate":
        if payload.get("source_sha256")!=case["source_sha256"] or payload.get("onset")!=case["onset"]:
            raise ValueError("Investigation source or onset mismatch")
        if payload.get("policy")!=POLICY:
            raise ValueError("Unknown investigation policy")
        new="investigated"
    else:
        if payload.get("decision") not in {"escalate","monitor","close review"}:
            raise ValueError("Invalid disposition")
        new="closed"
    event={"sequence":len(events)+1,"previous_hash":events[-1]["hash"] if events else GENESIS,
           "recorded_at_utc":datetime.now(timezone.utc).isoformat(),
           "case_id":case["id"],"candidate":case,"action":action,"status":new,
           "actor":actor,"reason":reason,"payload":payload}
    # Detach caller-owned dictionaries to avoid accidental mutation.
    event=json.loads(canonical(event))
    event["hash"]=digest(event)
    return [*events,event]


def analyze(frame, case, as_of):
    """Use only rows through the user-selected replay cutoff, never injected labels."""
    source=fingerprint(frame)
    if source!=case["source_sha256"]:
        raise ValueError("Selected telemetry differs from confirmed incident source")
    values=validate_metrics(frame)
    onset=int(case["onset"])
    as_of=int(as_of)
    if onset not in values.index or as_of not in values.index or as_of<onset or as_of-onset>=7200:
        raise ValueError("Select observed onset/cutoff within a two-hour window")
    clipped=values.loc[values.index<=as_of].reset_index()
    result={"policy":POLICY,"source_sha256":source,"onset":onset,"as_of":as_of,
            "ranking":[],"evidence":[],"associations":[],"uncertainty":[],"outcome":"abstained"}
    try:
        table,edges=investigate(clipped,onset,as_of-onset+1)
    except ValueError as exc:
        result["uncertainty"]=[str(exc)]
        return result
    table=table.sort_values(["median_abs_z","service"],ascending=[False,True])
    result["evidence"]=json.loads(table.to_json(orient="records"))
    result["associations"]=edges
    supported=table[(table.median_abs_z>=3)&(table.fraction_above_3z>=.5)&
                    (table.observed_fraction>=.5)&(table.incident_observations>=2)]
    if supported.empty:
        result["uncertainty"].append("No service meets sustained evidence and coverage rules.")
    elif len(supported)>1 and supported.iloc[0].median_abs_z < 1.25*supported.iloc[1].median_abs_z:
        result["uncertainty"].append("Leading candidates are too close (ratio below 1.25).")
    else:
        result["ranking"]=supported.service.tolist()
        result["outcome"]="hypothesis"
    result["uncertainty"].append("Metric deviations and baseline associations are not causal proof or calibrated probabilities.")
    return result


def export(events):
    if not verify(events):
        raise ValueError("Audit integrity check failed")
    return canonical({"schema":"nexora-session-audit-v1","events":events,
                      "head_hash":events[-1]["hash"] if events else GENESIS,
                      "limitations":"Self-reported actors; local session only; hashes are not signatures or external timestamps."})


def verify_export(document):
    """Check schema, internal chain and recorded head; no external authentication."""
    if not isinstance(document,dict) or document.get("schema")!="nexora-session-audit-v1":
        return False
    events=document.get("events")
    if not isinstance(events,list) or any(not isinstance(e,dict) for e in events):
        return False
    return verify(events) and document.get("head_hash")== (events[-1]["hash"] if events else GENESIS)
