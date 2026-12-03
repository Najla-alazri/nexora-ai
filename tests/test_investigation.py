import copy
import json
import numpy as np
import pandas as pd
import pytest

from src.investigation import fingerprint,candidate,append,analyze,status,verify,export


def sample(normal=False):
    rng=np.random.default_rng(42)
    x=rng.normal(10,1,240)
    if not normal:
        x[120:]+=30
    return pd.DataFrame({"time":range(240),"db_cpu":x,"api_cpu":rng.normal(10,1,240)})


def test_human_gate_and_audit_transitions():
    f=sample()
    c=candidate(fingerprint(f),120,"manual")
    result=analyze(f,c,150)
    with pytest.raises(ValueError):
        append([],c,"investigate","reviewer","note",result)
    e=append([],c,"review","reviewer","needs checking",{"decision":"deferred"})
    e=append(e,c,"review","reviewer","operator verified",{"decision":"confirmed"})
    e=append(e,c,"investigate","reviewer","inspect",result)
    e=append(e,c,"disposition","reviewer","reviewed evidence",{"decision":"escalate"})
    assert status(e,c["id"])=="closed" and verify(e)
    assert len(json.loads(export(e))["events"])==4
    with pytest.raises(ValueError):
        append(e,c,"investigate","reviewer","note",result)


def test_dismissed_and_required_reason():
    f=sample()
    c=candidate(fingerprint(f),120,"manual")
    with pytest.raises(ValueError):
        append([],c,"review","","note",{"decision":"confirmed"})
    e=append([],c,"review","reviewer","not a fault",{"decision":"dismissed"})
    with pytest.raises(ValueError):
        append(e,c,"investigate","reviewer","note",analyze(f,c,150))


def test_tamper_and_source_guard():
    f=sample()
    c=candidate(fingerprint(f),120,"manual")
    e=append([],c,"review","reviewer","note",{"decision":"confirmed"})
    bad=copy.deepcopy(e)
    bad[0]["reason"]="edited"
    assert not verify(bad)
    with pytest.raises(ValueError):
        export(bad)
    other=f.copy()
    other.loc[200,"db_cpu"]=500
    with pytest.raises(ValueError):
        analyze(other,c,150)
    result=analyze(f,c,150)
    result["source_sha256"]="a"*64
    with pytest.raises(ValueError):
        append(e,c,"investigate","reviewer","note",result)


def test_cutoff_invariance_and_explanation():
    f=sample()
    c=candidate(fingerprint(f),120,"manual")
    a=analyze(f,c,150)
    assert a["ranking"][0]=="db" and a["evidence"][0]["median_change"]>20
    f.loc[151:,"db_cpu"]=9000
    b=analyze(f,candidate(fingerprint(f),120,"manual"),150)
    for k in ["evidence","ranking","associations","uncertainty"]:
        assert a[k]==b[k]


def test_abstain_normal_ambiguity_and_insufficient():
    f=sample(True)
    a=analyze(f,candidate(fingerprint(f),120,"manual"),150)
    assert a["outcome"]=="abstained"
    f=sample()
    f["api_cpu"]=f["db_cpu"]
    a=analyze(f,candidate(fingerprint(f),120,"manual"),150)
    assert not a["ranking"] and any("too close" in s for s in a["uncertainty"])
    a=analyze(f,candidate(fingerprint(f),5,"manual"),10)
    assert a["outcome"]=="abstained" and a["evidence"]==[]


def test_export_validation_and_truncation():
    from src.investigation import verify_export
    f=sample()
    c=candidate(fingerprint(f),120,"manual")
    e=append([],c,"review","reviewer","confirmed",{"decision":"confirmed"})
    e=append(e,c,"investigate","reviewer","inspect",analyze(f,c,150))
    doc=json.loads(export(e))
    assert verify_export(doc)
    doc["events"].pop()
    assert not verify_export(doc)
    assert not verify_export({"schema":"nexora-session-audit-v1","events":[None]})
