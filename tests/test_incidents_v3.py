import numpy as np
import pandas as pd
import pytest
from src.incidents_v3 import METHODS,GRID,Policy,prepare,replay,assess,select,diagnostic
from scripts.run_v3 import cohort


def frame():
    rng=np.random.default_rng(42)
    x=rng.normal(100,1,400)
    x[240:]+=40
    return pd.DataFrame({"time":range(400),"db_cpu":x,"api_cpu":rng.normal(100,1,400)})


def test_past_only_prefix():
    x=frame()
    a=prepare(x.iloc[:300])
    b=prepare(x)
    for m in METHODS:
        for i in range(2):
            pd.testing.assert_frame_equal(a[0][m][i],b[0][m][i].loc[a[0][m][i].index])


def test_service_independence_and_recovery():
    scores=pd.DataFrame({"a":[10.]*15,"b":[0.]*4+[10.]*4+[0.]*7})
    leaders=pd.DataFrame({"a":["a_cpu"]*15,"b":["b_cpu"]*15})
    events,ranks,_=replay(({METHODS[0]:(scores,leaders)},-1,0),METHODS[0],Policy(4.,3))
    assert [(e["service"],e["opened_at"],e["closed_at"]) for e in events]==[("a",2,None),("b",6,12)]
    assert ranks[6]==[]
    assert assess((events,ranks,scores),4,"b",-1,4)["root_service_detected"]==1


def test_missing_not_recovery_and_gap():
    scores=pd.DataFrame({"a":[10.,10.,10.,0.,0.,None,0.,0.,0.,0.,0.]})
    leaders=pd.DataFrame({"a":["a_cpu"]*len(scores)})
    e,_,_=replay(({METHODS[0]:(scores,leaders)},-1,0),METHODS[0],Policy(4.,3))
    assert e[0]["closed_at"]==10
    scores.index=[0,1,10,11,12,13,14,15,16,17,18]
    e,_,_=replay(({METHODS[0]:(scores,leaders)},-1,0),METHODS[0],Policy(4.,3))
    assert not e


def test_constant_and_strong_change():
    p=Policy(4.,3)
    constant=pd.DataFrame({"time":range(200),"db_cpu":[1.]*200})
    for m in METHODS:
        e,_,_=replay(prepare(constant),m,p)
        assert not e
    prep=prepare(frame())
    result=replay(prep,"Adaptive change",p)
    assert assess(result,240,"db",prep[1],p.threshold)["root_service_detected"]==1


def test_diagnostic_development_only_selector():
    assert diagnostic(frame(),240)["eligible_metrics"]==2
    rows=[{"case":str(i),"dataset":"RE1-OB","split":"development","method":m,
           "threshold":t,"persistence":p,"top1":.2,"detected":.5,"any_false_episode":.3,
           "false_episodes":1,"raw_fpr":.1} for m in METHODS for t,p in GRID for i in range(75)]
    df=pd.DataFrame(rows)
    policies,_=select(df)
    assert len(policies)==3
    with pytest.raises(ValueError):
        select(df.assign(split="holdout"))
    with pytest.raises(ValueError):
        select(df.iloc[:-1])


def test_holdout_overlap_guard():
    old=pd.DataFrame([{"dataset":"RE1-OB","case":"old","time_start":0,"time_end":10}])
    new=pd.DataFrame([{"dataset":"RE2-OB","case":str(i),"time_start":20+i*20,"time_end":25+i*20} for i in range(90)])
    assert len(cohort(pd.concat([old,new]),"holdout"))==90
    new.loc[0,"time_start"]=5
    with pytest.raises(ValueError):
        cohort(pd.concat([old,new]),"holdout")
