import numpy as np
import pandas as pd
import pytest
from src.full_benchmark import (PILOT, split_cases, calibrated_scores, persistent_flags,
                                evaluate_policies, select_policies)


def index_fixture():
    return pd.DataFrame([{"case":f"re1ob_{s}_{f}_{i}", "dataset":"RE1-OB",
                          "root_cause_service":s,"fault":f,"repetition":i,
                          "inject_time":1080,"n_timesteps":160,"n_metrics":2}
                         for s in ["cartservice","adservice","frontend","paymentservice","redis"]
                         for f in ["cpu","mem","disk","delay","loss"] for i in range(1,6)])


def sample():
    rng = np.random.default_rng(42)
    x = rng.normal(10, .1, 160)
    x[80:] += 20
    return pd.DataFrame({"time":np.arange(1000,1160),"cart_cpu":x,"web_latency":rng.normal(3,.01,160)})


def test_split():
    split = split_cases(index_fixture())
    assert split.split.value_counts().to_dict() == {"development":75,"validation":25,"test":25}
    assert PILOT.issubset(set(split[split.split.eq("development")].case))
    assert split.groupby(["root_cause_service","fault","split"]).size().max()==3
    pd.testing.assert_frame_equal(split,split_cases(index_fixture().sample(frac=1,random_state=42)))


def test_persistence_causal():
    s = pd.Series([5.,5.,5.,5.,float("nan"),5.,5.,5.], index=[1,2,3,5,6,7,8,9])
    assert persistent_flags(s,4,3).tolist()==[False,False,True,False,False,False,False,True]


def test_calibration_future_isolation():
    frame=sample()
    first=calibrated_scores(frame)
    frame.loc[159,"cart_cpu"]=99999
    second=calibrated_scores(frame)
    for method in first:
        pd.testing.assert_series_equal(first[method][0],second[method][0])
        pd.testing.assert_series_equal(first[method][1].iloc[:-1],second[method][1].iloc[:-1])


def test_policy_selection():
    results=pd.DataFrame(evaluate_policies(sample(),1080)).assign(split="development")
    assert len(results)==20
    assert len(select_policies(results))==2
    with pytest.raises(ValueError):
        select_policies(results.assign(split="test"))

def test_locked_policies_match_grid_without_retuning():
    from src.full_benchmark import selected_rows
    full = pd.DataFrame(evaluate_policies(sample(), 1080)).assign(split="development")
    policies = select_policies(full)
    locked = pd.DataFrame(evaluate_policies(sample(), 1080, policies))
    assert len(locked) == 4
    expected = selected_rows(full, policies).drop(columns="split").reset_index(drop=True)
    # A wider grid can contain undetected cases, promoting delay to float.
    # Normalize only this nullable integer column; compare all values and other dtypes strictly.
    locked["delay_seconds"] = locked["delay_seconds"].astype("Int64")
    expected["delay_seconds"] = expected["delay_seconds"].astype("Int64")
    pd.testing.assert_frame_equal(locked, expected, check_exact=True)
    with pytest.raises(ValueError):
        evaluate_policies(sample(), 1080, {"Isolation Forest": (.95, 1)})
