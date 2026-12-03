import numpy as np
import pandas as pd
import pytest

from src.predictive import METHODS,synthetic,forecast,warning,walk_forward,summarize,scenario_bridge
from src.advanced_twin import default_config


def test_constant_and_interval_bounds():
    f=synthetic().iloc[:250].copy()
    f["value"]=40.
    for m in METHODS:
        out=forecast(f,m,30)
        assert np.allclose(out.point,40) and np.allclose(out.lower,40) and np.allclose(out.upper,40)
        assert out.calibration_count.eq(80).all()


def test_future_prefix_and_matured_errors():
    f=synthetic()
    g=f.copy()
    g.loc[240:,"value"]=0
    for m in METHODS:
        a,_=walk_forward(f,m,[240],30)
        b,_=walk_forward(g,m,[240],30)
        pd.testing.assert_frame_equal(a.drop(columns="actual"),b.drop(columns="actual"))
    out=forecast(f.iloc[:100],"Last value",20)
    assert out.calibration_count.iloc[-1]==21
    assert out.calibration_count.iloc[0]==40


def test_exact_linear_and_clipping():
    f=synthetic().iloc[:240].copy()
    f["value"]=np.arange(240)*.2+20
    out=forecast(f,"Linear trend",30)
    assert out.point.tolist()==pytest.approx([68+.2*i for i in range(30)])
    assert out.lower.tolist()==pytest.approx(out.upper.tolist())
    f["value"]=np.linspace(0,99,240)
    assert forecast(f,"Linear trend",60).point.le(100).all()


@pytest.mark.parametrize("bad",["gap","duplicate","nan","range"])
def test_validation(bad):
    f=synthetic().iloc[:240].copy()
    if bad=="gap":
        f=f.drop(index=10)
    elif bad=="duplicate":
        f.loc[1,"timestamp"]=f.loc[0,"timestamp"]
    elif bad=="nan":
        f.loc[0,"value"]=np.nan
    else:
        f.loc[0,"value"]=101
    with pytest.raises(ValueError):
        forecast(f,METHODS[0])


def test_threshold_warning_and_metrics():
    table=pd.DataFrame({"lead":[1,2,3],"point":[70,85,90],"upper":[85,90,95],"lower":[60,70,85]})
    w=warning(table,60,85)
    assert (w["upper_lead"],w["point_lead"],w["lower_lead"])==(1,2,3)
    assert warning(table,90,85)["status"]=="already at threshold"
    rows=pd.DataFrame({"actual":[1,3],"point":[1,1],"lower":[0,0],"upper":[2,2]})
    alerts=pd.DataFrame({"eligible":[True,True,False],"actual_crossing":[True,False,True],
        "actual_lead":[2,None,1],"point_alert":[True,True,True],"upper_alert":[False,True,True],
        "point_lead":[3,1,1],"upper_lead":[None,1,1]})
    s=summarize(rows,alerts)
    assert s["mae"]==1 and s["coverage"]==.5 and s["point_precision"]==.5
    assert s["point_recall"]==1 and s["point_crossing_mae_minutes"]==1


def test_bridge_explicit_assumption_and_clock():
    c=default_config()
    table=pd.DataFrame({"lead":[1,2,3],"point":[70,85,90],"upper":[85,90,95],"lower":[60,70,85]})
    r=scenario_bridge(c,table,60,85,"Database",.2,"point","operator","assumption")
    fault=next(f for f in r["config"]["faults"] if f["service"]=="Database")
    assert fault=={"service":"Database","start":1,"severity":.2}
    assert c["faults"][0]["severity"]==.6
    assert len(r["comparison"])==4
    with pytest.raises(ValueError):
        scenario_bridge(c,table,60,100,"Database",.2,"point","operator","assumption")
    with pytest.raises(ValueError):
        scenario_bridge(c,table,60,85,"Database",.2,"point","","assumption")


def test_irregular_subminute_spacing_rejected():
    f=synthetic().iloc[:240].copy()
    f.loc[100,"timestamp"]+=pd.Timedelta(seconds=1)
    with pytest.raises(ValueError):
        forecast(f,METHODS[0])
