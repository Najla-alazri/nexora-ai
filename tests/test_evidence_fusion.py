import numpy as np
import pandas as pd
import pytest

from src.evidence_fusion import METHODS,GRID,Policy,prepare,alerts,assess,summarize,select
from scripts.run_fusion import cohort


def frame():
    rng=np.random.default_rng(42)
    x=rng.normal(100,1,400)
    x[250:]+=40
    return pd.DataFrame({"time":range(400),"db_cpu":x,"api_cpu":rng.normal(100,1,400)})


def test_prefix_and_common_coverage():
    a=prepare(frame().iloc[:300])
    b=prepare(frame())
    assert a[1]==b[1]==179
    for m in METHODS:
        pd.testing.assert_frame_equal(a[0][m],b[0][m].loc[a[0][m].index])
        assert b[0][m].notna().equals(b[0][METHODS[0]].notna())


def test_single_fault_and_no_duplicate_alerts():
    s=pd.DataFrame({"a":[10.]*40,"b":[0.]*10+[10.]*30},index=range(180,220))
    p=Policy(4.,3)
    a,e,_=alerts(({METHODS[2]:s},179),METHODS[2],p)
    assert len(e)==2 and len(a)==1 and a[0]["time"]==182
    result=assess((a,e,s),185,"b",179,4.)
    assert result["matched"]==0 and result["pre_alerts"]==1
    assert result["pre_observed_seconds"]==5


def test_matching_and_pooled_rate():
    s=pd.DataFrame({"db":[10.]*400},index=range(400))
    n=[{"time":10,"ranking":["db"]},{"time":101,"ranking":["db"]},
       {"time":120,"ranking":["db"]},{"time":399,"ranking":["db"]}]
    result=assess((n,[],s),100,"db",-1,4.)
    assert result["matched"]==1 and result["unmatched"]==3 and result["delay_seconds"]==1
    assert result["top1"]==1
    summary=summarize(pd.DataFrame([{"method":"x",**result}]),["method"]).iloc[0]
    assert summary.alert_precision==.25 and summary.false_per_hour==36


def test_constant_and_abstention():
    x=pd.DataFrame({"time":range(250),"db_cpu":[1.]*250})
    for m in METHODS:
        a,e,_=alerts(prepare(x),m,Policy(4.,3))
        assert not a and not e


def test_selection_guard():
    rows=[{"case":str(i),"dataset":"RE1-OB","split":"development","method":m,
           "threshold":t,"persistence":p,**assess(([],[],pd.DataFrame({"db":[0.]*300})),200,"db",-1,t)}
          for m in METHODS for t,p in GRID for i in range(75)]
    df=pd.DataFrame(rows)
    policies,_=select(df)
    assert len(policies)==3
    with pytest.raises(ValueError):
        select(df.assign(split="holdout"))
    with pytest.raises(ValueError):
        select(df.iloc[:-1])


def test_overlap_guard():
    old=pd.DataFrame([{"dataset":"RE1-SS","case":str(i),"time_start":0,"time_end":10} for i in range(125)])
    new=pd.DataFrame([{"dataset":"RE2-SS","case":str(i),"time_start":20+i*20,"time_end":25+i*20} for i in range(90)])
    assert len(cohort(pd.concat([old,new]),"holdout"))==90
    new.loc[0,"time_start"]=5
    with pytest.raises(ValueError):
        cohort(pd.concat([old,new]),"holdout")
