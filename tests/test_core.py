from datetime import timedelta
import pandas as pd
import pytest
from src.telemetry import generate, validate
from src.detection import detect, evaluate


def test_reproducible():
    pd.testing.assert_frame_equal(generate(), generate())


def test_validation():
    df = generate()
    df.loc[0, 'cpu'] = 101
    with pytest.raises(ValueError):
        validate(df)


@pytest.mark.parametrize('method', ['Threshold', 'Robust Z-score', 'Isolation Forest'])
def test_detectors(method):
    raw = generate()
    scored = detect(raw, method)
    assert len(scored) == 1280
    assert scored.anomaly.any()
    assert scored.timestamp.min() == raw.timestamp.min() + timedelta(minutes=80)
    assert all(0 <= x <= 1 for x in evaluate(scored, raw).values())


def test_future_does_not_change_past_scores():
    raw = generate()
    earlier = detect(raw)
    raw.loc[raw.timestamp == raw.timestamp.max(), 'cpu'] = 100
    later = detect(raw)
    pd.testing.assert_frame_equal(earlier[earlier.timestamp < earlier.timestamp.max()], later[later.timestamp < later.timestamp.max()])
