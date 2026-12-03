import numpy as np
import pandas as pd
import pytest
from src.incidents_v2 import Policy, prepare, signals, lifecycle, replay, assess, select_policy, GRID

P=Policy(.95,2.,3,5)


def sample():
    rng=np.random.default_rng(42)
    x=rng.normal(10,1,400)
    x[220:]+=30
    return pd.DataFrame({"time":np.arange(400),"db_cpu":x,"api_cpu":rng.normal(10,1,400)})


def test_lifecycle_recovery_missing_and_confirmation():
    hits=pd.Series([True,True,True,False,False,None,False,False,False,False,False,True,True,True],
                   index=range(14))
    assert lifecycle(hits,P)==[{"opened_at":2,"closed_at":10},{"opened_at":13,"closed_at":None}]


def test_gap_cannot_confirm():
    assert lifecycle(pd.Series([True,True,True],index=[0,1,10]),P)==[]


def test_prefix_invariant():
    frame=sample()
    a=signals(prepare(frame.iloc[:300]),P)
    b=signals(prepare(frame),P)
    pd.testing.assert_frame_equal(a,b.loc[a.index])
    x,events,_,_=replay(frame.iloc[:350],P,window=30)
    y,full,_,_=replay(frame,P,window=30)
    assert [i["opened_at"] for i in events]==[i["opened_at"] for i in full if i["opened_at"]<350]
    lookup={i.triggered_at:i for i in y}
    for i in x:
        if i.published_at is not None:
            other=lookup[i.triggered_at]
            assert i.ranking==other.ranking
            if i.evidence is not None:
                pd.testing.assert_frame_equal(i.evidence,other.evidence)


def test_constant_no_alert():
    frame=pd.DataFrame({"time":range(300),"db_cpu":[1.]*300})
    incidents,events,_,_=replay(frame,P)
    assert not incidents and not events


def test_strong_fault_and_miss():
    incidents,_,sig,baseline=replay(sample(),P,window=30)
    rows=assess(incidents,sig.hit,220,"db",baseline)
    assert rows[0]["detected"]==1 and rows[0]["top1"]==1
    miss=assess([],sig.hit,220,"db",baseline)[0]
    assert miss["top1"]==0 and miss["grouping_miss"]==1


def test_development_only_selection():
    rows=[{"case":str(i),"dataset":"RE1-OB","split":"development","method":"Metric severity",
           "quantile":q,"strong_ratio":s,"persistence":p,"recovery":r,
           "top1":.5,"detected":.7,"any_false_episode":.2,"false_episodes":1}
          for q,s,p,r in GRID for i in range(75)]
    df=pd.DataFrame(rows)
    chosen,summary=select_policy(df)
    assert chosen==P and len(summary)==len(GRID)
    with pytest.raises(ValueError):
        select_policy(df.assign(split="holdout"))
    with pytest.raises(ValueError):
        select_policy(df.iloc[:-1])
