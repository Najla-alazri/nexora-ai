import numpy as np
import pandas as pd
import pytest

from src.adaptive_forecast import (METHODS,Policy,synthetic,forecast,issue_history,warning,
    sustained,select,GRID,DEV_SEEDS,TEST_SEEDS,bridge)
from src.advanced_twin import default_config


def test_prefix_invariance():
    f=synthetic("Mixed",2000)
    v=f.value.to_numpy()
    a=issue_history(v[:300],30,Policy(30,2.))
    b=issue_history(v,30,Policy(30,2.))
    np.testing.assert_allclose(a[0],b[0][:301],equal_nan=True)
    np.testing.assert_allclose(a[1],b[1][:301],equal_nan=True)
    assert a[2][300]==b[2][300] and a[3][300]==b[3][300]


def test_seasonal_exact_and_interval():
    f=synthetic("Stable",2000).iloc[:300].copy()
    f["value"]=50+10*np.sin(2*np.pi*np.arange(300)/60)
    p,_=forecast(f,"Seasonal naive",Policy(30,2.))
    assert p.point.tolist()==pytest.approx(f.value.iloc[240:270].tolist())
    assert p.upper.tolist()==pytest.approx(p.lower.tolist())
    for m in METHODS:
        p,_=forecast(f,m,Policy(30,2.))
        assert (p.lower<=p.point).all() and (p.upper>=p.point).all()


def test_drift_fallback():
    v=np.r_[np.full(300,20.),np.full(10,90.)]
    h=issue_history(v,30,Policy(30,2.))
    assert h[3][301] and h[2][301]=="Last value"


def test_sustained_and_warning():
    assert sustained([80,90,80,90,90,90],85)==4
    assert sustained([90,90],85) is None
    t=pd.DataFrame({"point":[80,85,85,85],"upper":[90]*4,"lower":[70]*4})
    w=warning(t,80,85,True)
    assert w["status"]=="review under drift" and w["leads"]=={"lower":None,"point":2,"upper":1}


def test_selection_only_development():
    rows=[{"stage":"development","policy":list(p),"mae":i,"coverage":.9} for i,p in enumerate(GRID)]
    assert select(rows)==list(GRID[0])
    rows[0]["stage"]="holdout"
    with pytest.raises(ValueError):
        select(rows)
    assert not set(DEV_SEEDS)&set(TEST_SEEDS)


def test_scenario_paths_and_no_crossing():
    c=default_config()
    t=pd.DataFrame({"point":[80,85,85,85],"upper":[90]*4,"lower":[70]*4})
    r=bridge(c,t,80,85,"Database",.2,"operator","Assumption")
    cases={x["path"]:x for x in r["cases"]}
    assert not cases["lower"]["crossing_in_simulation"]
    assert cases["point"]["lead_minutes"]==2
    assert cases["upper"]["lead_minutes"]==1
    assert cases["lower"]["comparison"][1]["direct_cost_omr"]==0
    assert c["faults"][0]["severity"]==.6
    assert cases["lower"]["config"]["faults"][0]["service"]=="Network"
