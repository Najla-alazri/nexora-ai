"""Leakage-safe time-series benchmark for RCAEval RE1 metric recordings."""
import numpy as np
import pandas as pd

METHODS = ("Robust Z-score", "Standard Z-score")


def validate_metrics(frame: pd.DataFrame) -> pd.DataFrame:
    """Validate the published wide format without changing metric units."""
    if frame.empty or not frame.columns.is_unique or "time" not in frame:
        raise ValueError("Expected a nonempty wide table with unique columns and time")
    metrics = [c for c in frame if c != "time"]
    if not metrics or any(not isinstance(c, str) or "_" not in c for c in metrics):
        raise ValueError("Expected service_metric columns")
    time = pd.to_numeric(frame["time"], errors="raise")
    if not np.isfinite(time).all() or (time % 1 != 0).any() or time.duplicated().any():
        raise ValueError("Invalid or duplicate Unix-second timestamps")
    values = frame[metrics].apply(pd.to_numeric, errors="raise").replace([np.inf, -np.inf], np.nan)
    values.index = pd.Index(time.astype("int64"), name="time")
    return values.sort_index()


def score_metrics(frame: pd.DataFrame, method: str, threshold: float = 4.0) -> pd.DataFrame:
    """Fit on the first third only; do not accept injection labels or case IDs."""
    if method not in METHODS or not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("Invalid method or threshold")
    values = validate_metrics(frame)
    cut = len(values) // 3
    if cut < 20:
        raise ValueError("At least 60 rows are required")
    baseline, observed = values.iloc[:cut], values.iloc[cut:]
    eligible = baseline.count() >= max(20, cut / 2)
    baseline = baseline.loc[:, eligible]
    observed = observed.loc[:, eligible]
    if baseline.shape[1] == 0:
        raise ValueError("No sufficiently observed calibration metrics")
    if method == "Robust Z-score":
        center = baseline.median()
        scale = (baseline - center).abs().median() * 1.4826
    else:
        center = baseline.mean()
        scale = baseline.std(ddof=0)
    # Constant baseline: use a relative numerical floor, not future observations.
    floor = center.abs().clip(lower=1.0) * 1e-6
    scale = scale.clip(lower=floor)
    deviation = (observed - center).abs() / scale
    score = deviation.max(axis=1)
    evidence = deviation.fillna(-np.inf).idxmax(axis=1).where(score.notna())
    return pd.DataFrame({"score": score, "evidence_metric": evidence, "anomaly": score >= threshold})


def evaluate_case(frame: pd.DataFrame, inject_time: int, method: str, threshold: float = 4.0) -> dict:
    """Evaluate pre/post injection proxy labels, not a verified outage interval."""
    values = validate_metrics(frame)
    cut = len(values) // 3
    if cut < 20 or not values.index[cut] < inject_time <= values.index[-1]:
        raise ValueError("Injection must follow calibration and leave pre/post evaluation rows")
    scored = score_metrics(frame, method, threshold)
    available = scored[scored.score.notna()]
    labels = available.index >= inject_time
    pred = available.anomaly.to_numpy(dtype=bool)
    tp, fp = int((labels & pred).sum()), int((~labels & pred).sum())
    fn, tn = int((labels & ~pred).sum()), int((~labels & ~pred).sum())
    if tp + fn == 0 or fp + tn == 0:
        raise ValueError("Both phases need observed evaluation rows")
    detected = available.index[labels & pred]
    return {
        "method": method, "precision": tp / max(1, tp + fp),
        "recall": tp / (tp + fn), "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "false_positive_rate": fp / (fp + tn),
        "first_post_injection_flag_seconds": int(detected[0] - inject_time) if len(detected) else None,
        "scored_rows": len(available), "unobserved_rows": len(scored) - len(available),
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
    }
