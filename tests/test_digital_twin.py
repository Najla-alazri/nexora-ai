import pytest
from src.digital_twin import (NODES,EDGES,DEFAULTS,Intervention,propagate,simulate,compare,sensitivity,decision_record,investigation_links)
from src.investigation import candidate,append,digest

def test_dependency_direction_and_diamond():
    nodes=("root","a","b","endpoint")
    edges=(("a","root",.5),("b","root",.8),("endpoint","a",.8),("endpoint","b",.5))
    assert propagate(nodes,edges,{"root":1})=={"root":1,"a":.5,"b":.8,"endpoint":.4}
    assert propagate(nodes,edges,{"endpoint":1})["root"]==0

@pytest.mark.parametrize("edges",[(("a","b",1),("b","a",1)),(("a","b",1),("a","b",1)),(("a","x",1),),(("a","b",1.1),)])
def test_invalid_topology(edges):
    with pytest.raises(ValueError):
        propagate(("a","b"),edges,{"a":1})

def test_hand_calculated_financial_exposure():
    nodes=("db","app")
    edges=(("app","db",.5),)
    streams=[("sales","app",600)]
    option=Intervention("Repair",10,10,1,.25,20)
    result=simulate(nodes,edges,"db",.5,60,streams,option)
    # 10*.5*.5 + 10*1*.5 + 40*.125*.5 = 10 equivalent endpoint minutes.
    assert result["service_equivalent_minutes"]["app"]==10
    assert result["exposure_omr"]==100
    assert result["total_omr"]==120

def test_reference_and_zero_impact():
    rows=compare(NODES,EDGES,"Database",0,60,[("sales","API Gateway",0)],DEFAULTS)
    assert rows[0]["total_omr"]==0 and rows[0]["net_avoided_omr"]==0
    assert rows[1]["net_avoided_omr"]==-120
    with pytest.raises(ValueError):
        compare(NODES,EDGES,"Database",.5,60,[("sales","API Gateway",600)],DEFAULTS[1:])

def test_horizon_and_invalid_inputs():
    r=simulate(("a",),(),"a",1,10,[("sales","a",60)],Intervention("late",20,0,0,0,3))
    assert r["total_omr"]==13 and not r["completion_within_horizon"]
    for bad in [float("nan"),-1,1.5]:
        with pytest.raises(ValueError):
            simulate(("a",),(),"a",bad,10,[("sales","a",60)],DEFAULTS[0])
    with pytest.raises(ValueError):
        simulate(("a",),(),"a",1,10,[("sales","a",60),("sales","a",60)],DEFAULTS[0])

def test_sensitivity_and_monotonic_rates():
    args=(NODES,EDGES,"Database",.6,120,[("sales","API Gateway",600)],DEFAULTS)
    summary,grid=sensitivity(*args,.25)
    assert len(grid)==108 and all(r["scenarios"]==27 for r in summary)
    base=compare(*args)
    for r in base:
        selected=next(x for x in summary if x["name"]==r["name"])
        assert selected["min_omr"]<=r["total_omr"]<=selected["max_omr"]
    same,_=sensitivity(*args,0)
    assert all(x["min_omr"]==x["max_omr"] for x in same)

def test_record_reference_and_digest():
    c=candidate("a"*64,120,"manual")
    e=append([],c,"review","operator","confirmed",{"decision":"confirmed"})
    e=append(e,c,"investigate","operator","review",{"source_sha256":"a"*64,"onset":120,"as_of":150,
             "policy":"human-rca-v1","ranking":["Database"],"outcome":"hypothesis"})
    args=(NODES,EDGES,"Database",.6,60,[("sales","API Gateway",600)],DEFAULTS,.25,"Defer decision","operator","need evidence",e)
    record=decision_record(*args,e[-1]["hash"])
    assert record["investigation"]["case_id"]==c["id"]
    assert record["sha256"]==digest({k:v for k,v in record.items() if k!="sha256"})
    with pytest.raises(ValueError):
        decision_record(*args,"missing")
    e[0]["reason"]="tampered"
    with pytest.raises(ValueError):
        investigation_links(e)


def test_default_scenario_against_hand_calculation():
    rows=compare(NODES,EDGES,"Database",.6,120,[("sales","API Gateway",600)],DEFAULTS)
    expected=[583.2,302.25,202.103,342.02]
    assert [r["total_omr"] for r in rows]==pytest.approx(expected)
    assert [r["net_avoided_omr"] for r in rows]==pytest.approx([expected[0]-x for x in expected])


def test_reserved_trace_names_rejected():
    with pytest.raises(ValueError):
        propagate(("minute","a"),(),{"a":1})
