"""Chronological calibration and explainable anomaly flags."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_score, recall_score, f1_score
from src.telemetry import METRICS, validate


def detect(frame: pd.DataFrame, method: str = 'Robust Z-score', sensitivity: float = 4.0) -> pd.DataFrame:
    if method not in ['Threshold', 'Robust Z-score', 'Isolation Forest'] or not 2 <= sensitivity <= 6:
        raise ValueError('Invalid detector settings')
    results = []
    for _, group in validate(frame).groupby('service', sort=False):
        group = group.copy()
        cut = len(group) // 3
        if cut < 20:
            raise ValueError('Each service needs at least 60 observations')
        baseline = group[METRICS].iloc[:cut]
        observed = group[METRICS].iloc[cut:]
        median = baseline.median()
        scale = (baseline - median).abs().median().mul(1.4826).clip(lower=.01)
        z = (observed - median).abs() / scale
        if method == 'Threshold':
            evidence = observed / pd.Series([85, 85, 250, 5], index=METRICS)
            flagged = evidence.max(axis=1) >= 1
        elif method == 'Robust Z-score':
            evidence = z
            flagged = z.max(axis=1) >= sensitivity
        else:
            model = IsolationForest(n_estimators=100, contamination='auto', random_state=42, n_jobs=1)
            model.fit(baseline)
            evidence = z
            flagged = pd.Series(model.decision_function(observed) < -(sensitivity-2)*.025, index=observed.index)
        scored = group.iloc[cut:].copy()
        scored['anomaly'] = flagged.to_numpy()
        scored['evidence_metric'] = evidence.idxmax(axis=1).to_numpy()
        scored['evidence_score'] = evidence.max(axis=1).to_numpy()
        scored['severity'] = np.where(flagged, np.where(z.max(axis=1) >= 8, 'Critical', 'Warning'), 'Normal')
        results.append(scored)
    return pd.concat(results, ignore_index=True)


def evaluate(scored: pd.DataFrame, truth: pd.DataFrame) -> dict:
    joined = scored.merge(truth[['service', 'timestamp', 'ground_truth']], on=['service', 'timestamp'], validate='one_to_one')
    if len(joined) != len(scored) or joined.empty:
        raise ValueError('Ground truth coverage mismatch')
    y, p = joined.ground_truth, joined.anomaly
    return {'Precision': precision_score(y, p, zero_division=0), 'Recall': recall_score(y, p, zero_division=0), 'F1': f1_score(y, p, zero_division=0), 'False positive rate': float((p & ~y).sum()/max(1, (~y).sum()))}
