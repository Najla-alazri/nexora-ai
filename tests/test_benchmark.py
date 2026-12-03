import numpy as np
import pandas as pd
import pytest

from src.benchmark import METHODS, evaluate_case, score_metrics, validate_metrics


def sample():
    rng = np.random.default_rng(42)
    x = rng.normal(10, .1, 90)
    x[60:] += 20
    return pd.DataFrame({"time": np.arange(1000, 1090), "cart_cpu": x,
                         "web_latency": rng.normal(3, .01, 90)})


@pytest.mark.parametrize("method", METHODS)
def test_benchmark_detection(method):
    result = evaluate_case(sample(), 1060, method)
    assert result["recall"] == 1
    assert result["first_post_injection_flag_seconds"] == 0
    assert result["scored_rows"] == 60


@pytest.mark.parametrize("method", METHODS)
def test_no_future_leakage(method):
    frame = sample()
    prior = score_metrics(frame, method)
    frame.loc[89, "cart_cpu"] = 10000
    pd.testing.assert_frame_equal(prior.iloc[:-1], score_metrics(frame, method).iloc[:-1])


def test_bad_timestamps_and_injection():
    frame = sample()
    frame.loc[1, "time"] = frame.loc[0, "time"]
    with pytest.raises(ValueError):
        validate_metrics(frame)
    with pytest.raises(ValueError):
        evaluate_case(sample(), 1001, METHODS[0])


def test_missing_not_filled_from_future():
    frame = sample()
    frame.loc[40, ["cart_cpu", "web_latency"]] = np.nan
    scored = score_metrics(frame, METHODS[0])
    assert pd.isna(scored.loc[1040, "score"])
    assert evaluate_case(frame, 1060, METHODS[0])["unobserved_rows"] == 1
