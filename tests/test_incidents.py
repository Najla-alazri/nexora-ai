import numpy as np
import pandas as pd
import pytest
from src.incidents import replay, detector, episode_starts, evaluate_incidents


def sample(normal=False):
    rng=np.random.default_rng(42)
    x=rng.normal(10,1,500)
    y=rng.normal(10,1,500)
    if not normal:
        x[240:]+=30
        y[240:]+=5
    return pd.DataFrame({"time":np.arange(500),"db_cpu":x,"api_cpu":y})


def test_causal_detector_prefix():
    frame=sample()
    a,t,e=detector(frame.iloc[:300])
    b,u,f=detector(frame)
    assert t==u and e==f
    pd.testing.assert_series_equal(a,b.loc[a.index])


def test_episode_grouping():
    score=pd.Series([2.,0.,2.,2.,2.],index=[1,2,10,131,132])
    assert episode_starts(score,1,120)==[1,131]


def test_completed_investigation_prefix():
    frame=sample()
    a,_,_,_=replay(frame.iloc[:400],60,20)
    b,_,_,_=replay(frame,60,20)
    lookup={i.triggered_at:i for i in b}
    for item in a:
        if item.published_at is not None:
            other=lookup[item.triggered_at]
            assert item.ranking==other.ranking and item.published_at==other.published_at
            if item.evidence is not None:
                pd.testing.assert_frame_equal(item.evidence,other.evidence)


def test_pending_and_miss_accounting():
    records=evaluate_incidents([],240,"db",119)
    assert all(r["top1"]==0 and r["detected"]==0 and r["rr"]==0 for r in records)
    with pytest.raises(ValueError):
        replay(sample().iloc[:100])


def test_no_alert_on_constant_baseline():
    frame=pd.DataFrame({"time":range(300),"db_cpu":[1.]*300})
    incidents,_,_,_=replay(frame)
    assert not incidents


def test_evidence_baseline_fixed():
    from src.rca import investigate
    frame=sample()
    table,_=investigate(frame,240,120,baseline_end=119)
    assert table.baseline_observations.eq(120).all()
    row=table.set_index("service").loc["db"]
    assert row.median_change>20 and row.fraction_above_3z>.9
