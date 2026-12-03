import numpy as np
import pandas as pd
import pytest
from src.rca import investigate, rank_services, rank_metrics, synthetic_case, METHODS


def sample():
    rng=np.random.default_rng(42)
    x=rng.normal(10,1,240)
    y=rng.normal(10,1,240)
    x[120:180]+=30
    y[120:180]+=8
    return pd.DataFrame({"time":np.arange(240),"db_cpu":x,"api_cpu":y})


def test_ranking_and_evidence():
    table,edges=investigate(sample(),120,60,[("api","db")])
    assert edges[0]["kind"]=="supplied caller-to-dependency"
    for method in METHODS:
        assert rank_services(table,method)[0]=="db"
    assert table.set_index("service").loc["db","neighbor_support"]>0


def test_future_window_not_used():
    frame=sample()
    a,e=investigate(frame,120,60)
    frame.loc[180:,"db_cpu"]=99999
    b,f=investigate(frame,120,60)
    pd.testing.assert_frame_equal(a,b)
    assert e==f


def test_normal_abstention():
    frame=pd.DataFrame({"time":range(60),"db_cpu":[1.]*60})
    table,_=investigate(frame,30,10)
    assert rank_services(table,METHODS[0])==[]


def test_missing_truth_and_metrics():
    assert rank_metrics(["a","b","c"],"b")["rr"]==.5
    assert rank_metrics(["a","b","c"],"b")["top3"]==1
    assert rank_metrics(["a"],"b")["rr"]==0
    assert rank_metrics([],"a")["abstained"]==1


def test_invalid_dependencies():
    with pytest.raises(ValueError):
        investigate(sample(),120,60,[("api","unknown")])
    with pytest.raises(ValueError):
        investigate(sample(),10,60)


def test_synthetic_scenario():
    frame,onset,edges=synthetic_case("Database saturation")
    table,_=investigate(frame,onset,600,edges)
    assert rank_services(table,METHODS[1])[0]=="Database"
