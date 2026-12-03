"""Reproducible telemetry and strict schema validation."""
import numpy as np
import pandas as pd

METRICS = ['cpu', 'memory', 'latency_ms', 'error_pct']
SERVICES = ['API Gateway', 'Application', 'Authentication', 'Database', 'Payment', 'Network', 'Storage', 'Backup']


def generate(seed: int = 42, scenario: str = 'Database saturation') -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frames = []
    effects = {
        'Database saturation': {'Database': [35, 20, 280, 12], 'Application': [10, 5, 180, 6], 'API Gateway': [5, 0, 120, 4]},
        'CPU overload': {'Application': [50, 5, 200, 8]},
        'Memory pressure': {'Authentication': [10, 45, 100, 6]},
        'Network latency': {'Network': [5, 0, 400, 10], 'API Gateway': [0, 0, 200, 5]},
        'Normal': {},
    }
    if scenario not in effects:
        raise ValueError('Unknown scenario')
    for service in SERVICES:
        values = rng.normal([40, 45, 80, 1], [5, 5, 12, .25], (240, 4))
        truth = np.zeros(240, dtype=bool)
        if service in effects[scenario]:
            values[150:190] += effects[scenario][service]
            truth[150:190] = True
        values = np.maximum(values, 0)
        values[:, [0, 1, 3]] = np.minimum(values[:, [0, 1, 3]], 100)
        frame = pd.DataFrame(values, columns=METRICS)
        frame['timestamp'] = pd.date_range('2026-01-01', periods=240, freq='min', tz='UTC')
        frame['service'] = service
        frame['ground_truth'] = truth
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def validate(frame: pd.DataFrame) -> pd.DataFrame:
    required = ['timestamp', 'service', *METRICS]
    if not set(required).issubset(frame.columns) or frame.empty:
        raise ValueError('Missing required columns or empty data')
    out = frame[required].copy()
    out['timestamp'] = pd.to_datetime(out['timestamp'], utc=True, errors='raise')
    if out['service'].isna().any() or out['timestamp'].isna().any():
        raise ValueError('Missing service or timestamp')
    out['service'] = out['service'].astype(str).str.strip()
    if out['service'].eq('').any() or out.duplicated(['service', 'timestamp']).any():
        raise ValueError('Blank service or duplicate service/timestamp')
    for metric in METRICS:
        out[metric] = pd.to_numeric(out[metric], errors='raise')
        if not np.isfinite(out[metric]).all() or (out[metric] < 0).any():
            raise ValueError(f'Invalid {metric}')
        if metric != 'latency_ms' and (out[metric] > 100).any():
            raise ValueError(f'{metric} must be 0–100')
    return out.sort_values(['service', 'timestamp']).reset_index(drop=True)
