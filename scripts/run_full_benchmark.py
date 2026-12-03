"""Download the pinned case index and 125 recordings; publish compact reproducible results."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import time
import subprocess
import sys

import pandas as pd
from scripts.run_benchmark import REPO, download
from src.full_benchmark import REVISION, split_cases, evaluate_policies, select_policies, selected_rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path("data/raw/rcaeval"))
    p.add_argument("--output", type=Path, default=Path("data/processed/benchmark"))
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    root = args.cache / REVISION
    args.output.mkdir(parents=True, exist_ok=True)

    def obtain(relative):
        target = root / relative
        if not target.exists():
            if args.offline:
                raise FileNotFoundError(target)
            download(f"https://huggingface.co/datasets/{REPO}/resolve/{REVISION}/{relative}", target)
        return target, hashlib.sha256(target.read_bytes()).hexdigest()

    index, index_hash = obtain("cases.parquet")
    cases = split_cases(pd.read_parquet(index))
    cases.to_csv(args.output/"splits.csv", index=False)

    def process(row, locked_policies):
        case = row.case
        if not re.fullmatch(r"re1ob_[a-zA-Z0-9-]+_(cpu|mem|disk|delay|loss)_[1-5]", case):
            raise ValueError("Unexpected case directory")
        metric_path, digest = obtain(f"{case}/metrics.parquet")
        inject_path, inject_digest = obtain(f"{case}/inject_time.txt")
        frame = pd.read_parquet(metric_path)
        inject = int(inject_path.read_text().strip())
        if inject != row.inject_time or len(frame) != row.n_timesteps or frame.shape[1]-1 != row.n_metrics:
            raise ValueError("Case index mismatch")
        records = evaluate_policies(frame, inject, locked_policies)
        meta = {"case": case, "split": row.split, "fault": row.fault, "service": row.root_cause_service}
        provenance = {**meta, "rows": len(frame), "metrics": frame.shape[1]-1,
                      "metric_sha256": digest, "inject_sha256": inject_digest}
        return [{**meta, **r} for r in records], provenance

    start = time.perf_counter()
    records, manifests, errors = [], [], []
    policies = None
    # Only development runs a policy grid; other splits receive locked settings.
    for split in ("development", "validation", "test"):
        rows = list(cases[cases.split.eq(split)].itertuples(index=False))
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [(row, pool.submit(process, row, policies)) for row in rows]
            for row, future in futures:
                try:
                    result, manifest = future.result()
                    records.extend(result)
                    manifests.append(manifest)
                    print(f"OK {row.split} {row.case}", flush=True)
                except Exception as exc:
                    errors.append({"case": row.case, "split": row.split, "error": str(exc)})
                    print(f"ERROR {row.case}: {exc}", flush=True)
        if split == "development":
            if errors:
                break
            policies = select_policies(pd.DataFrame(records))
            print("LOCKED DEVELOPMENT POLICIES", json.dumps(policies), flush=True)
    pd.DataFrame(manifests).to_csv(args.output/"provenance.csv", index=False)
    (args.output/"errors.json").write_text(json.dumps(errors, indent=2), encoding="utf-8")
    if errors or len(manifests)!=125:
        raise RuntimeError(f"Benchmark incomplete: {len(manifests)}/125; see errors.json")
    all_rows = pd.DataFrame(records)
    chosen = selected_rows(all_rows, policies)
    if len(chosen) != 500 or chosen.duplicated(["case","method"]).any() or not chosen.groupby("case").size().eq(4).all():
        raise RuntimeError("Incomplete or duplicate case-method results")
    chosen.to_csv(args.output/"case-results.csv", index=False)
    summary = chosen.groupby(["split","method"])[["precision","recall","f1","fpr","delay_seconds"]].mean().reset_index()
    summary["cases"] = chosen.groupby(["split","method"]).size().to_numpy()
    summary["detected_cases"] = chosen.groupby(["split","method"]).delay_seconds.count().to_numpy()
    summary.to_csv(args.output/"summary.csv", index=False)
    meta = {"dataset":"RE1-OB", "revision":REVISION, "index_sha256":index_hash,
            "cases":125, "loaded_rows":sum(m["rows"] for m in manifests),
            "policy_selection":"development macro F1 minus FPR", "policies":policies,
            "elapsed_seconds":round(time.perf_counter()-start,3),
            "labels":"pre/post injection proxy; not verified outage intervals"}
    (args.output/"environment.txt").write_text(subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True), encoding="utf-8")
    (args.output/"metadata.json").write_text(json.dumps(meta,indent=2), encoding="utf-8")
    print("BENCHMARK_METADATA",json.dumps(meta),flush=True)
    print("BENCHMARK_SUMMARY", summary.to_json(orient="records"), flush=True)


if __name__ == "__main__":
    main()
