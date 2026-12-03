"""Download a bounded RCAEval pilot, then evaluate locally. No credentials."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import pandas as pd
import requests

from src.benchmark import METHODS, evaluate_case, validate_metrics

REPO = "phamquiluan/RCAEval"
PILOT = ("re1ob_cartservice_mem_4", "re1ob_cartservice_delay_5")
MAX_BYTES = 30_000_000


def download(url: str, target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    temporary = target.with_suffix(target.suffix + ".part")
    try:
        with requests.get(url, stream=True, timeout=(15, 45)) as response:
            response.raise_for_status()
            total = 0
            with temporary.open("wb") as handle:
                for chunk in response.iter_content(65536):
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise ValueError("File exceeds pilot size limit")
                    handle.write(chunk)
                    digest.update(chunk)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="main", help="HF revision; resolved to immutable SHA")
    parser.add_argument("--cache", type=Path, default=Path("data/raw/rcaeval"))
    parser.add_argument("--offline", action="store_true", help="Use a previously downloaded immutable revision")
    args = parser.parse_args()
    revision = args.revision
    if not args.offline:
        response = requests.get(f"https://huggingface.co/api/datasets/{REPO}/revision/{revision}", timeout=30)
        response.raise_for_status()
        revision = response.json()["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Expected a 40-character dataset commit SHA")
    root = args.cache / revision
    records = []
    for case in PILOT:
        files = {}
        for filename in ("metrics.parquet", "inject_time.txt"):
            target = root / case / filename
            if args.offline:
                files[filename] = hashlib.sha256(target.read_bytes()).hexdigest()
            else:
                files[filename] = download(f"https://huggingface.co/datasets/{REPO}/resolve/{revision}/{case}/{filename}", target)
        frame = pd.read_parquet(root / case / "metrics.parquet")
        inject = int((root / case / "inject_time.txt").read_text().strip())
        validated = validate_metrics(frame)
        print(json.dumps({"case": case, "revision": revision, "shape": list(frame.shape),
                          "columns": list(frame.columns), "time_min": int(validated.index.min()),
                          "time_max": int(validated.index.max()), "inject_time": inject,
                          "sha256": files}), flush=True)
        for method in METHODS:
            records.append({"case": case, **evaluate_case(frame, inject, method)})
    result = {"dataset": "RE1-OB", "revision": revision, "pilot_cases": len(PILOT),
              "threshold": 4.0, "labels": "pre/post injection proxy, not verified outage",
              "results": records}
    (root / "pilot-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
