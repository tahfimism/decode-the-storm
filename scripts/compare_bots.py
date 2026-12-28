"""Compare compatible benchmark evidence and explain the candidate decision."""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from m2_common import ROOT, bench, delta, groups, matched, read, write


def verify(bot, report):
    data = Path(bot).read_bytes()
    if bench.digest(data) != report["controller_sha256"] or bench.ENGINE != report["engine_fingerprint"]:
        raise ValueError("Official check inputs differ from benchmark")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / Path(bot).name
        path.write_bytes(data)
        result = subprocess.run([sys.executable, str(ROOT / "run.py"), "--bot", str(path), "--check", "--all"],
                                cwd=ROOT, capture_output=True, text=True, timeout=300)
    scores = {name: float(score) for name, score in re.findall(
        r"Checking scenario: ([^\r\n]+)\.json.*?Score:\s+([\d.]+)", result.stdout, re.S)}
    expected = {r["scenario"]: r["total_score"] for r in groups(report).get("public", [])}
    return dict(exit=result.returncode, official_public=scores, benchmark_public=expected,
                passed=result.returncode == 0 and len(scores) == 4 and scores == expected)


def decide(changes, verified, min_gain, tolerance, tails):
    reasons = []
    if verified is False:
        return "REJECT", ["Official verification failed"]
    if any(v["candidate"]["errors"] for v in changes.values()):
        return "REJECT", ["Candidate has failed maps"]
    if "synthetic" not in changes:
        return "REVIEW", ["Synthetic evidence unavailable"]
    syn = changes["synthetic"]["delta"]
    reasons.append(f"Synthetic Final {syn['final']:+.2f}, minimum {syn['min']:+.2f}")
    review = verified is not True or syn["final"] < min_gain or syn["min"] < -tolerance
    if verified is None:
        reasons.append("Official determinism unverified")
    if syn["final"] < -tolerance:
        return "REJECT", reasons
    if "validation" not in tails:
        review = True
        reasons.append("Validation evidence unavailable")
    for key, tail in tails.items():
        reasons.append(f"{key} P10 {tail['p10']:+.2f}, weighted {tail['final']:+.2f}")
        review |= min(tail["p10"], tail["final"], tail["min"]) < -tolerance
        if tail["failures"]:
            return "REJECT", reasons + [f"{key} failures {tail['failures']}"]
        review |= tail["safety_regression"]
    for name, change in changes.items():
        s = change["candidate"]
        diff = change["delta"]
        for metric in ("nfz", "invalid", "crashes"):
            if s[metric] or (diff[metric] or 0) > 0:
                reasons.append(f"{name} {metric} {s[metric]}")
                review = True
        if name == "public" and diff["final"] < -tolerance:
            review = True
            reasons.append(f"Public Final {diff['final']:+.2f}")
        if any(s[k] >= limit*0.9 for k, limit in zip(
                ("max_init_cpu_ms", "max_cpu_ms", "max_wall_ms"), bench.LIMITS)):
            review = True
            reasons.append(f"{name} used at least 90% of a time limit")
    return ("REVIEW" if review else "KEEP"), reasons


def compare(base, candidate, check=None, pools=None, min_gain=1, tolerance=2):
    pairs = matched(base, candidate)
    fields = ("total_score", "val", "sla", "eff", "safe", "early", "delivered", "crashes", "nfz",
              "invalid", "cpu_ms", "max_wall_ms")
    maps = [dict(scenario=a["scenario"], suite=a["suite"],
                 **{k: delta(a.get(k), b.get(k)) for k in fields}) for a, b in pairs]
    maps.sort(key=lambda r: r["total_score"])
    changes = {}
    for name, rows in groups(base).items():
        candidate_rows = groups(candidate)[name]
        summaries = []
        for data in (rows, candidate_rows):
            s = bench.summarize_suite(data)
            for k in ("val", "sla", "eff", "safe", "early", "cpu_ms"):
                s["sum_" + k] = sum(r[k] for r in data) if all(r.get(k) is not None for r in data) else None
            summaries.append(s)
        a, b = summaries
        changes[name] = dict(base=a, candidate=b,
                             delta={k: delta(a[k], b[k]) for k in a if k not in ("best", "worst")})
    tails = {}
    for name, directory in (pools or {}).items():
        virtual = read(directory / "virtual.json")
        if virtual["engine_fingerprint"] != base["engine_fingerprint"]:
            raise ValueError("Different virtual engine")
        stats = []
        for slot, report in (("base", base), ("candidate", candidate)):
            pool = read(directory / (slot + ".json"))
            if (pool["controller_sha256"] != report["controller_sha256"]
                    or virtual[slot]["controller_sha256"] != report["controller_sha256"]
                    or pool["engine_fingerprint"] != report["engine_fingerprint"]
                    or pool["benchmark_version"] != report["benchmark_version"]
                    or bench.suite_hash(pool["results"]) != virtual["suite_fingerprint"]
                    or set(groups(pool)) != {name}):
                raise ValueError(f"Incompatible {name} evidence")
            stats.append(bench.summarize_suite(pool["results"]))
        tails[name] = dict(p10=delta(virtual["base"]["p10"], virtual["candidate"]["p10"]),
                           final=delta(stats[0]["final"], stats[1]["final"]),
                           min=delta(stats[0]["min"], stats[1]["min"]), failures=stats[1]["errors"],
                           safety_regression=any((stats[1][k] or 0) > (stats[0][k] or 0)
                                                 for k in ("nfz", "invalid", "crashes")))
    recommendation, reasons = decide(changes, check and check["passed"], min_gain, tolerance, tails)
    return dict(base=base["controller_sha256"], candidate=candidate["controller_sha256"],
                engine_fingerprint=base["engine_fingerprint"], suite_fingerprint=base["suite_fingerprint"],
                official=check, thresholds=dict(min_gain=min_gain, tolerance=tolerance),
                recommendation=recommendation, reasons=reasons, suites=changes, maps=maps,
                improvements=[m for m in reversed(maps) if m["total_score"] > 0][:3],
                regressions=[m for m in maps if m["total_score"] < 0][:3],
                paired=tails, holdout="PASS" if "holdout" in tails else "NOT RUN")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--verify", type=Path, help="Run official determinism checks on these candidate bytes")
    for name in ("development", "validation", "holdout"):
        parser.add_argument("--" + name, type=Path, help="Paired virtual result directory")
    parser.add_argument("--min-gain", type=float, default=1)
    parser.add_argument("--tolerance", type=float, default=2)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    base, candidate = read(args.base), read(args.candidate)
    check = verify(args.verify, candidate) if args.verify else None
    pools = {k: getattr(args, k) for k in ("development", "validation", "holdout") if getattr(args, k)}
    result = compare(base, candidate, check, pools, args.min_gain, args.tolerance)
    if args.out:
        write(args.out, result)
    print(result["recommendation"], result["reasons"], "holdout", result["holdout"])
    for name, data in result["suites"].items():
        print(name, data["delta"], data["base"]["worst"], "->", data["candidate"]["worst"])
    for row in result["maps"]:
        print(row["scenario"], row["total_score"])


if __name__ == "__main__":
    main()
