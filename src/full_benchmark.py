"""Case-level development-only alert policy selection for RE1-OB."""
from itertools import product
import math
import pandas as pd
from sklearn.ensemble import IsolationForest
from src.benchmark import validate_metrics, score_metrics

REVISION = "8b6c06a7a15bcecdbf70b611a13b789c5925dc17"
PILOT = {"re1ob_cartservice_mem_4", "re1ob_cartservice_delay_5"}
SPLITS = ("development", "validation", "test")
GRID = tuple(product((.95, .99, .995), (1, 3, 5)))
BASELINES = ("Standard Z-score", "Robust Z-score")
CALIBRATED = ("Calibrated Robust Z", "Isolation Forest")


def split_cases(index: pd.DataFrame) -> pd.DataFrame:
    """Stratify repeated injections by service/fault; keep exposed pilot in development."""
    cols = ["case", "dataset", "root_cause_service", "fault", "repetition", "inject_time", "n_timesteps", "n_metrics"]
    out = index.loc[index.dataset.eq("RE1-OB"), cols].copy()
    if len(out) != 125 or not out.case.is_unique:
        raise ValueError("Expected exactly 125 unique RE1-OB cases")
    out["split"] = ""
    for _, group in out.groupby(["root_cause_service", "fault"]):
        if set(group.repetition) != {1, 2, 3, 4, 5} or len(group) != 5:
            raise ValueError("Unexpected repetition grid")
        for row in group.itertuples():
            out.loc[row.Index, "split"] = SPLITS[0 if row.repetition <= 3 else row.repetition - 3]
        for row in group[group.case.isin(PILOT)].itertuples():
            if out.loc[row.Index, "split"] != "development":
                swap = group.loc[group.repetition.eq(3)].index[0]
                out.loc[swap, "split"] = out.loc[row.Index, "split"]
                out.loc[row.Index, "split"] = "development"
    if out.split.value_counts().to_dict() != {"development": 75, "validation": 25, "test": 25}:
        raise ValueError("Unexpected split counts")
    if not PILOT.issubset(set(out.loc[out.split.eq("development"), "case"])):
        raise ValueError("Pilot leakage")
    return out.sort_values("case").reset_index(drop=True)


def calibrated_scores(frame: pd.DataFrame) -> dict:
    """Train first sixth, calibrate next sixth, score remainder without onset labels."""
    values = validate_metrics(frame)
    cut, train_end = len(values)//3, len(values)//6
    if train_end < 20 or cut-train_end < 20:
        raise ValueError("Insufficient chronological calibration")
    train = values.iloc[:train_end]
    cols = train.columns[train.count() >= max(20, len(train)/2)]
    if len(cols) == 0:
        raise ValueError("No eligible metric columns")
    train = train[cols]
    later = values[cols].iloc[train_end:]
    center = train.median()
    mad = (train-center).abs().median()*1.4826
    std = train.std(ddof=0)
    floor = center.abs().clip(lower=1)*1e-6
    scale = mad.where(mad > floor, std).clip(lower=floor)
    robust = ((later-center).abs()/scale).max(axis=1)
    # Median imputation uses training only; incomplete rows with <50% coverage abstain.
    usable = later.notna().sum(axis=1) >= math.ceil(len(cols)/2)
    model = IsolationForest(n_estimators=64, max_samples=min(256, len(train)), random_state=42, n_jobs=1)
    model.fit(train.fillna(center))
    isolation = pd.Series(-model.score_samples(later.fillna(center)), index=later.index).where(usable)
    offset = cut-train_end
    return {name: (series.iloc[:offset].dropna(), series.iloc[offset:])
            for name, series in zip(CALIBRATED, (robust, isolation))}


def persistent_flags(score: pd.Series, threshold: float, count: int) -> pd.Series:
    """Trailing consecutive one-second observations; no future lookahead."""
    hit = score.ge(threshold) & score.notna()
    breaks = (~hit) | (score.index.to_series().diff().ne(1))
    run = hit.astype(int).groupby(breaks.cumsum()).cumsum()
    return hit & run.ge(count)


def measure(score: pd.Series, flags: pd.Series, inject: int) -> dict:
    available = score.notna()
    y = score.index.to_numpy() >= inject
    p = flags.to_numpy(dtype=bool)
    a = available.to_numpy()
    tp, fp = int((y & p & a).sum()), int((~y & p & a).sum())
    fn, tn = int((y & ~p & a).sum()), int((~y & ~p & a).sum())
    if not tp+fn or not fp+tn:
        raise ValueError("No observed rows on both sides of injection")
    hits = score.index[y & p & a]
    return {"precision": tp/max(1,tp+fp), "recall": tp/(tp+fn),
            "f1": 2*tp/max(1,2*tp+fp+fn), "fpr": fp/(fp+tn),
            "delay_seconds": int(hits[0]-inject) if len(hits) else None,
            "scored_rows": int(a.sum()), "unobserved_rows": int((~a).sum()),
            "tp": tp, "fp": fp, "tn": tn, "fn": fn}


def evaluate_policies(frame: pd.DataFrame, inject: int, policies: dict | None = None) -> list[dict]:
    """Grid search only when policies is None; otherwise evaluate the locked pair."""
    if policies is not None and (set(policies) != set(CALIBRATED) or any(tuple(p) not in GRID for p in policies.values())):
        raise ValueError("Invalid locked policies")
    values = validate_metrics(frame)
    if len(values)<120 or not values.index[len(values)//3] < inject <= values.index[-1]:
        raise ValueError("Injection overlaps calibration or evaluation is incomplete")
    records = []
    for method in BASELINES:
        scored = score_metrics(frame, method)
        records.append({"method": method, "quantile": 0., "persistence": 1,
                        **measure(scored.score, scored.anomaly, inject)})
    for method, (cal, observed) in calibrated_scores(frame).items():
        if len(cal)<20:
            raise ValueError("Insufficient observed calibration scores")
        for q, count in (GRID if policies is None else (policies[method],)):
            threshold = float(cal.quantile(q))
            flags = persistent_flags(observed, threshold, count)
            records.append({"method": method, "quantile": q, "persistence": count,
                            **measure(observed, flags, inject)})
    return records


def select_policies(dev: pd.DataFrame) -> dict:
    """Select only on development case macro F1 minus macro FPR; deterministic ties."""
    if set(dev.split) != {"development"}:
        raise ValueError("Selection requires development cases only")
    chosen = {}
    for method in CALIBRATED:
        rows = dev[dev.method.eq(method)]
        summary = rows.groupby(["quantile", "persistence"])[["f1", "fpr"]].mean().reset_index()
        summary["utility"] = summary.f1-summary.fpr
        best = summary.sort_values(["utility", "fpr", "quantile", "persistence"],
                                   ascending=[False, True, False, True]).iloc[0]
        chosen[method] = (float(best["quantile"]), int(best.persistence))
    return chosen


def selected_rows(records: pd.DataFrame, policies: dict) -> pd.DataFrame:
    mask = records.method.isin(BASELINES)
    for method, (q, count) in policies.items():
        mask |= records.method.eq(method) & records["quantile"].eq(q) & records.persistence.eq(count)
    return records.loc[mask].copy()
