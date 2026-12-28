"""Shared I/O and consistency checks for local M2 analysis."""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import bench
from skyfleet.scoring import aggregate_round_scores


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(data, indent=2, allow_nan=False) + "\n"
    if path.exists() and read(path) == data:
        return
    with path.open("x", encoding="utf-8") as f:
        f.write(encoded)


def analyze_cli(description, fn):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("report", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    data = fn(read(args.report))
    if args.out:
        write(args.out, data)
        print(args.out)
    else:
        print(json.dumps(data, indent=2))


def groups(report):
    result = {}
    seen = set()
    for row in report["results"]:
        name = row["scenario"]
        if name in seen or not math.isfinite(row["total_score"]) or row["total_score"] < 0:
            raise ValueError(f"Invalid score or duplicate scenario {name}")
        seen.add(name)
        result.setdefault(row["suite"], []).append(row)
    if not seen:
        raise ValueError("No evidence")
    return result


def matched(a, b):
    for report in (a, b):
        groups(report)
        if report["suite_fingerprint"] != bench.suite_hash(report["results"]):
            raise ValueError("Invalid scenario fingerprint")
    for key in ("suite_fingerprint", "engine_fingerprint", "benchmark_version", "limits_ms", "sandboxed"):
        if a[key] != b[key]:
            raise ValueError(f"Incompatible {key}")
    lookup = {r["scenario"]: r for r in b["results"]}
    return [(r, lookup[r["scenario"]]) for r in a["results"]]


def final(scores):
    return aggregate_round_scores(scores)["final_score"]


def delta(x, y):
    return round(y - x, 6) if x is not None and y is not None else None


def rate(x, y):
    return x / y if x is not None and y else None
