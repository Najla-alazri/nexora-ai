from copy import deepcopy
import pytest
from src.advanced_twin import default_config,evaluate,sensitivity,record,executive_report
from src.digital_twin import DEFAULTS,compare
from src.investigation import digest


def simple():
    return {"nodes":["a","b","end"],"edges":[["end","a",.5],["end","b",.5]],
            "horizon":60,"faults":[{"service":"a","start":0,"severity":.8},
                                   {"service":"b","start":30,"severity":1.}],
            "streams":[{"name":"sales","endpoint":"end","rate_omr_hour":600.}],
            "plans":[{"name":"No action","actions":[]},{"name":"Fix a","actions":[
                {"service":"a","delay":10,"duration":0,"disruption":0.,"residual":0.,"cost_omr":20.}]}],
            "constraints":{"budget_omr":100.,"max_endpoint_minutes":60.,"max_severe_minutes":60,
                           "severe_threshold":.4,"completion_deadline":60}}


def test_overlapping_faults_and_break_even():
    base,fix=evaluate(simple())
    # 30*.4 + 30*.5 = 27 equivalent minutes, NOT 39.
    assert base["exposure_omr"]==pytest.approx(270)
    assert fix["exposure_omr"]==pytest.approx(190)
    assert fix["total_omr"]==pytest.approx(210)
    assert fix["break_even_intervention_cost_omr"]==pytest.approx(80)
    assert fix["break_even_rate_multiplier"]==pytest.approx(.25)
    assert fix["net_avoided_omr"]==pytest.approx(60)
    assert base["severe_minutes"]==30
    assert fix["pareto"] and not base["pareto"]
    c=simple()
    c["streams"][0]["rate_omr_hour"]*=.25
    a,b=evaluate(c)
    assert a["total_omr"]==pytest.approx(b["total_omr"])


def test_single_source_matches_v1():
    c=simple()
    c["faults"]=c["faults"][:1]
    c["plans"]= [{"name":o.name,"actions":[] if o.name=="No action" else [{
        "service":"a","delay":o.delay_minutes,"duration":o.disruption_minutes,
        "disruption":o.disruption_fraction,"residual":o.residual_fraction,"cost_omr":o.direct_cost_omr}]} for o in DEFAULTS]
    old=compare(c["nodes"],c["edges"],"a",.8,60,[("sales","end",600)],DEFAULTS)
    assert [r["total_omr"] for r in evaluate(c)]==pytest.approx([r["total_omr"] for r in old])


def test_constraint_exclusion_and_no_feasible():
    c=simple()
    c["constraints"]["budget_omr"]=0
    assert not evaluate(c)[1]["feasible"]
    c["constraints"]["max_endpoint_minutes"]=0
    assert not any(r["feasible"] or r["pareto"] for r in evaluate(c))
    with pytest.raises(ValueError):
        record(c,.25,"Fix a","reviewer","test")
    summary,_=sensitivity(c,.25)
    assert all(r["worst_feasible_regret_omr"] is None for r in summary)


def test_pareto_tradeoff_and_ties():
    c=simple()
    c["plans"][1]["actions"][0]["cost_omr"]=90
    assert all(r["pareto"] for r in evaluate(c))
    duplicate=deepcopy(c["plans"][1])
    duplicate["name"]="Equivalent"
    c["plans"].append(duplicate)
    assert all(r["pareto"] for r in evaluate(c))


@pytest.mark.parametrize("change",["cycle","unknown","duplicate_fault","duplicate_target","duplicate_stream","nan","bad_horizon","missing"])
def test_invalid_config(change):
    c=simple()
    if change=="cycle":
        c["edges"].append(["a","end",1.])
    elif change=="unknown":
        c["edges"].append(["end","x",1.])
    elif change=="duplicate_fault":
        c["faults"].append(deepcopy(c["faults"][0]))
    elif change=="duplicate_target":
        c["plans"][1]["actions"]*=2
    elif change=="duplicate_stream":
        c["streams"]*=2
    elif change=="nan":
        c["faults"][0]["severity"]=float("nan")
    elif change=="bad_horizon":
        c["horizon"]=0
    else:
        del c["constraints"]
    with pytest.raises(ValueError):
        evaluate(c)


def test_late_and_harmful_intervention():
    c=simple()
    a=c["plans"][1]["actions"][0]
    a.update(delay=90,duration=10)
    r=evaluate(c)[1]
    assert not r["feasible"] and r["break_even_rate_multiplier"] is None
    a.update(delay=0,duration=60,disruption=1.)
    r=evaluate(c)[1]
    assert r["break_even_intervention_cost_omr"]<0 and r["break_even_rate_multiplier"] is None


def test_sensitivity_and_snapshot_report():
    c=default_config()
    summary,grid=sensitivity(c,.25)
    assert len(grid)==27*len(c["plans"])
    assert all(0<=r["pareto_scenarios"]<=r["feasible_scenarios"]<=27 for r in summary)
    r=record(c,.25,"Defer decision","operator","Validate topology first")
    assert r["sha256"]==digest({k:v for k,v in r.items() if k!="sha256"})
    c["horizon"]=15
    assert r["assumptions"]["horizon"]==120
    report=executive_report(r)
    assert r["sha256"] in report and "FULL ASSUMPTIONS" in report and "NOT ACTUAL" in report


def test_default_totals_and_constraints():
    c=default_config()
    rows=evaluate(c)
    assert [r["total_omr"] for r in rows]==pytest.approx([583.2,369.203,353.175,388.86])
    assert [r["feasible"] for r in rows]==[False,True,True,True]
    assert [r["name"] for r in rows if r["pareto"]]==["Repair both"]
    assert [r["break_even_intervention_cost_omr"] for r in rows]==pytest.approx([0,248.997,395.025,299.34])


def test_strict_schema_and_record_digest():
    from src.advanced_twin import topology_positions,verify_record
    c=default_config()
    pos=topology_positions(c)
    assert all(pos[caller][1]>pos[dep][1] for caller,dep,_ in c["edges"])
    snapshot=record(c,0.,"Defer decision","operator","Verify")
    assert verify_record(snapshot)
    snapshot["reason"]="edited"
    assert not verify_record(snapshot)
    for key,value in [("horizon",120.),("horizon",True),("extra",1)]:
        bad=deepcopy(c)
        bad[key]=value
        with pytest.raises(ValueError):
            evaluate(bad)
    bad=deepcopy(c)
    bad["faults"][0]["severity"]=True
    with pytest.raises(ValueError):
        evaluate(bad)
