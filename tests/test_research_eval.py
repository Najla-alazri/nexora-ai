import numpy as np
import pandas as pd
from src.research_eval import METHODS,scores,evaluate,aggregate,paired_bootstrap,failures
from src.evidence_fusion import prepare
from src.rca import synthetic_case


def frame():
    x,_,_=synthetic_case("Database saturation")
    x["time"]=np.arange(len(x))+1000
    return x


def test_original_fusion_parity():
    x=frame()
    a,b=scores(x)
    old,c=prepare(x)
    assert b==c
    for name in old:
        pd.testing.assert_frame_equal(a[name],old[name])
    assert (a["Any evidence"]>=a["Evidence fusion"]).all().all()
    assert (a["All evidence"]<=a["Evidence fusion"]).all().all()


def test_short_and_contaminated():
    x=frame()
    assert all(r["failure"]=="insufficient warmup" for r in evaluate(x.iloc[:100],1050,"Database").values())
    assert all(r["calibration_overlap"]==1 for r in evaluate(x,1150,"Database").values())


def test_paired_metrics_and_failure_counts():
    x=frame()
    records=[]
    for i in range(3):
        for m,a in evaluate(x,1190,"Database").items():
            records.append({"dataset":"test","case":str(i),"root":"Database","fault":str(i),"method":m,**a})
    d=pd.DataFrame(records)
    assert len(aggregate(d))==len(METHODS)
    a=paired_bootstrap(d,100)
    assert a==paired_bootstrap(d,100)
    assert len(a)==24
    assert sum(r["cases"] for r in failures(d))==len(d)
