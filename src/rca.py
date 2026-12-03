"""Explainable metric-based RCA; associations are hypotheses, not causal proof."""
import numpy as np
import pandas as pd
from itertools import combinations
from src.benchmark import validate_metrics

METHODS = ("Metric severity", "Graph-assisted")
WINDOW_SECONDS = 120
EDGE_THRESHOLD = .6
GRAPH_WEIGHT = .25


def investigate(frame: pd.DataFrame, onset: int, window_seconds: int = WINDOW_SECONDS,
                dependencies: list[tuple[str, str]] | None = None, *, baseline_end: int | None = None) -> tuple[pd.DataFrame, list[dict]]:
    """Use pre-onset calibration and a bounded post-onset window; no root labels."""
    if not 1 <= window_seconds <= 7200:
        raise ValueError("Window must be 1–7200 seconds")
    values = validate_metrics(frame)
    if baseline_end is not None and baseline_end >= onset:
        raise ValueError("Baseline must end before investigation onset")
    baseline = values.loc[values.index < onset]
    if baseline_end is not None:
        baseline = baseline.loc[baseline.index <= baseline_end]
    observed = values.loc[(values.index >= onset) & (values.index < onset + window_seconds)]
    if len(baseline) < 20 or len(observed) < 2:
        raise ValueError("Need at least 20 pre-onset and two in-window observations")
    eligible = (baseline.count() >= max(20, len(baseline)/2)) & (observed.count() >= max(2, len(observed)/2))
    baseline, observed = baseline.loc[:, eligible], observed.loc[:, eligible]
    if baseline.empty:
        raise ValueError("No sufficiently observed metrics")
    center = baseline.median()
    mad = (baseline-center).abs().median()*1.4826
    floor = center.abs().clip(lower=1)*1e-6
    scale = mad.where(mad > floor, baseline.std(ddof=0)).clip(lower=floor)
    normal = (baseline-center)/scale
    deviation = ((observed-center)/scale).abs()
    metric_score = deviation.median()
    # Service name is the prefix before the first underscore (RE1-OB schema).
    groups = {}
    for metric in metric_score.index:
        groups.setdefault(metric.split("_",1)[0], []).append(metric)
    evidence, profiles = [], {}
    for service, cols in sorted(groups.items()):
        strongest = sorted(cols, key=lambda c: (-metric_score[c], c))[0]
        z = float(metric_score[strongest])
        profiles[service] = normal[cols].median(axis=1)
        hits = deviation[strongest].dropna()
        hits = hits[hits >= 3]
        evidence.append({"service":service, "metric":strongest, "median_abs_z":z,
                         "baseline_median":float(center[strongest]),
                         "incident_median":float(observed[strongest].median()),
                         "median_change":float(observed[strongest].median()-center[strongest]),
                         "fraction_above_3z":float((deviation[strongest].dropna()>=3).mean()),
                         "baseline_observations":int(baseline[strongest].count()),
                         "incident_observations":int(observed[strongest].count()),
                         "first_metric_flag_seconds":int(hits.index[0]-onset) if len(hits) else None,
                         "observed_fraction":float(observed[strongest].notna().mean()),
                         "severity_score":float(np.log1p(z))})
    edges = []
    if dependencies is None:
        correlation = pd.DataFrame(profiles).corr(min_periods=20)
        for a,b in combinations(sorted(groups),2):
            weight = abs(correlation.loc[a,b])
            if pd.notna(weight) and weight >= EDGE_THRESHOLD:
                edges.append({"source":a,"target":b,"weight":float(weight),"kind":"baseline association"})
    else:
        seen = set()
        for a,b in dependencies:
            if a not in groups or b not in groups or a == b or (a,b) in seen:
                raise ValueError("Invalid or duplicate dependency")
            seen.add((a,b))
            edges.append({"source":a,"target":b,"weight":1.,"kind":"supplied caller-to-dependency"})
    table = pd.DataFrame(evidence).set_index("service")
    severity = table.severity_score.to_dict()
    neighbors = {s:[] for s in groups}
    for edge in edges:
        a,b,w = edge["source"],edge["target"],edge["weight"]
        # For directed dependency graphs, callers support a dependency hypothesis.
        neighbors[b].append((a,w))
        if dependencies is None:
            neighbors[a].append((b,w))
    support = {s:sum(severity[n]*w for n,w in links)/sum(w for _,w in links) if links else 0.
               for s,links in neighbors.items()}
    table["neighbor_support"] = pd.Series(support)
    table["graph_score"] = table.severity_score * (1 + GRAPH_WEIGHT * table.neighbor_support)
    table["graph_boost"] = table.graph_score-table.severity_score
    table["supporting_services"] = [", ".join(sorted(n for n,_ in neighbors[s])) for s in table.index]
    return table.reset_index(), edges


def rank_services(table: pd.DataFrame, method: str) -> list[str]:
    if method not in METHODS:
        raise ValueError("Unknown RCA method")
    # Abstain when no metric shows sustained evidence; no arbitrary normal-case rank.
    if table.median_abs_z.max() < 3:
        return []
    score = "severity_score" if method == METHODS[0] else "graph_score"
    return table.sort_values([score,"service"], ascending=[False,True]).service.tolist()


def rank_metrics(ranking: list[str], truth: str) -> dict:
    rank = ranking.index(truth)+1 if truth in ranking else None
    return {"rank":rank, "top1":int(rank == 1), "top3":int(rank is not None and rank<=3),
            "top5":int(rank is not None and rank<=5), "rr":1/rank if rank else 0.,
            "candidate_count":len(ranking), "abstained":int(not ranking)}


def synthetic_case(scenario: str):
    from src.telemetry import generate, METRICS
    raw = generate(scenario=scenario)
    wide = raw.pivot(index="timestamp", columns="service", values=METRICS)
    wide.columns = [f"{service}_{metric}" for metric,service in wide.columns]
    # Use explicit minute-to-second conversion to preserve the original sampling cadence.
    wide.insert(0,"time",wide.index.map(lambda t:int(t.timestamp())))
    onset = int(raw.timestamp.min().timestamp())+150*60
    edges = [("API Gateway","Application"),("API Gateway","Authentication"),
             ("API Gateway","Network"),("Application","Database"),
             ("Application","Payment"),("Database","Storage"),("Storage","Backup")]
    return wide.reset_index(drop=True), onset, edges
