#!/usr/bin/env python3
"""Official-engine benchmark wrapper across public, synthetic, and adversarial suites.

Reuses the official sandbox loader, scenario runner and scoring functions.
The worker records a timestamp around decide() so a stuck bot can be stopped.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import platform
import re
import statistics
import json
import multiprocessing
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import run as official_run  # noqa: E402
from tools.stress_gen import validate, make_synthetic_suite, make_adversarial_suite
from skyfleet.scoring import PRIORITY_WEIGHTS, compute_order_freshness, aggregate_round_scores  # noqa: E402
from skyfleet.security import validate_bot_source  # noqa: E402


def public_maps(root: Path) -> list[Path]:
    paths = sorted((root / "scenarios").glob("*.json"))
    if len(paths) != 4:
        raise ValueError(f"Expected 4 official public maps, found {len(paths)}.")
    return paths


def list_suite_paths(suite: str, complete=False) -> list[tuple[str, Path]]:
    suites = ("public", "synthetic", "adversarial") if suite == "all" else (suite,)
    out: list[tuple[str, Path]] = []
    for s in suites:
        paths = public_maps(ROOT) if s == "public" else sorted((ROOT / "synthetic_scenarios" / s).glob("*.json"))
        if not paths or (s == "synthetic" and len(paths) < 7):
            raise ValueError(f"Incomplete {s} suite ({len(paths)} maps). Run tools/stress_gen.py.")
        if complete and s != "public":
            expected = make_synthetic_suite() if s == "synthetic" else make_adversarial_suite()
            if {p.stem for p in paths} != {sc["id"] for sc in expected}:
                raise ValueError(f"Incomplete or unexpected {s} inventory")
        out.extend((s, path) for path in paths)
    if suite == "all" and sum(s != "public" for s, _ in out) < 10:
        raise ValueError("Expected at least 10 private-proxy maps. Run tools/stress_gen.py.")
    return out


def timing_error(result: dict[str, Any]) -> str:
    limits = (
        ("init_cpu_ms", official_run.MAX_INIT_CPU_MS),
        ("cpu_total_ms", official_run.MAX_TOTAL_CPU_MS),
        ("max_tick_ms", official_run.MAX_TICK_WALL_MS),
    )
    return ", ".join(
        f"{key}={result[key]} exceeds {limit} ms"
        for key, limit in limits if result[key] > limit
    )


class TickTimeout(TimeoutError):
    def __init__(self, elapsed_ms: float):
        self.elapsed_ms = round(elapsed_ms, 3)
        super().__init__(f"max_tick_ms={self.elapsed_ms} exceeds {official_run.MAX_TICK_WALL_MS} ms")


def _run_map(snapshot, path, tag, tick_start, output):
    """Run one map in isolation. Only the official runner measures CPU and scores."""
    try:
        cls, _, module, load_ms = official_run._load_controller_class(
            snapshot, sandboxed=True, suppress_output=True
        )

        class WatchedController:
            def __init__(self, config):
                self.controller = cls(config)
                if hasattr(self.controller, "select_fleet"):
                    self.select_fleet = self.controller.select_fleet

            def decide(self, state):
                tick_start.value = time.perf_counter()
                try:
                    return self.controller.decide(state)
                finally:
                    tick_start.value = -1  # Between ticks, past initialization.

        # This isolated worker retains the runner's final engine instance for
        # read-only order diagnostics. No replay recording or additional ticks.
        factory = official_run.SimulationEngine
        instances = []

        def observe(*args, **kwargs):
            instance = factory(*args, **kwargs)
            instances.append(instance)
            return instance

        official_run.SimulationEngine = observe
        result = official_run._run_single_scenario(
            WatchedController, path, record_replay=False, team_name=tag,
            bot_mod=module, load_cpu_ms=load_ms, suppress_output=True,
        )
        official_run.SimulationEngine = factory
        result["order_stats"] = order_stats(instances[-1]._all_orders)
        output.send(result)
    except Exception as exc:
        if isinstance(exc, OSError):
            output.send(exc)
        else:
            output.send(f"{type(exc).__name__}: {exc}")
    finally:
        output.close()


def run_map(snapshot: Path, path: Path, tag: str) -> dict[str, Any]:
    # The official runner only reports elapsed times after the last tick.
    # A separate process lets us stop even an infinite loop inside decide().
    ctx = multiprocessing.get_context("spawn")
    tick_start = ctx.RawValue("d", 0)
    reader, writer = ctx.Pipe(duplex=False)
    worker = ctx.Process(target=_run_map, args=(snapshot, path, tag, tick_start, writer))
    worker.start()
    writer.close()
    started = time.perf_counter()
    try:
        while not reader.poll(0.05):
            now = time.perf_counter()
            tick = tick_start.value
            if tick > 0 and (now - tick) * 1000 > official_run.MAX_TICK_WALL_MS:
                raise TickTimeout((now - tick) * 1000)
            # This local guard applies only before the first decision. The
            # official limits for startup and total decisions are CPU limits.
            if tick == 0 and now - started > 60:
                raise TimeoutError("benchmark worker stalled before its first tick for 60 seconds")
        result = reader.recv()
        if isinstance(result, OSError):
            raise result
        if isinstance(result, str):
            raise RuntimeError(result)
        return result
    finally:
        reader.close()
        worker.join(0.1)
        if worker.is_alive():
            worker.terminate()
            worker.join()
        worker.close()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(obj):
    return digest(json.dumps(obj, sort_keys=True, allow_nan=False).encode())


def engine_hash():
    paths = [ROOT / "run.py", *sorted((ROOT / "skyfleet").glob("*.py"))]
    return fingerprint({p.name: digest(p.read_bytes()) for p in paths})


# Calculate before tests temporarily redirect the output root.
ENGINE = engine_hash()
VERSION = digest(Path(__file__).read_bytes())
LIMITS = [official_run.MAX_INIT_CPU_MS, official_run.MAX_TOTAL_CPU_MS, official_run.MAX_TICK_WALL_MS]


def order_stats(orders):
    def value(o):
        return o["base_reward"] * PRIORITY_WEIGHTS[o["priority"]]

    done = [o for o in orders if o["status"] == "DELIVERED"]
    spoiled = sum(value(o) * (1 - compute_order_freshness(o)) *
                  (1 if o["delivered_tick"] <= o["deadline_tick"] else 0.5) for o in done)
    return dict(failed_orders=sum(o["status"] == "FAILED" for o in orders),
                expired_orders=sum(o["status"] == "EXPIRED" for o in orders),
                critical_total=sum(o["priority"] == "CRITICAL" for o in orders),
                critical_delivered=sum(o["priority"] == "CRITICAL" for o in done),
                hidden_total=sum(bool(o["recon_zone_id"]) for o in orders),
                hidden_delivered=sum(bool(o["recon_zone_id"]) for o in done),
                hidden_undelivered_value=round(sum(value(o) for o in orders
                    if o["recon_zone_id"] and o["status"] != "DELIVERED"), 3),
                total_possible_value=round(sum(map(value, orders)), 3),
                perishable_reward_loss=round(spoiled, 3))


def suite_hash(rows):
    return fingerprint(sorted((r["suite"], r["scenario"], r["scenario_hash"]) for r in rows))


def summarize_suite(rows):
    scores = [r["total_score"] for r in rows]
    agg = aggregate_round_scores(scores)
    summary = dict(count=len(rows), final=agg["final_score"], avg=agg["avg_score"], min=agg["min_score"],
                   max=max(scores), median=statistics.median(scores), stddev=statistics.pstdev(scores),
                   worst=rows[scores.index(min(scores))]["scenario"],
                   best=rows[scores.index(max(scores))]["scenario"],
                   errors=sum(bool(r["error"]) for r in rows))
    for key in ("crashes", "nfz", "invalid", "delivered", "total_orders", "recon_scanned", "recon_total"):
        values = [r.get(key) for r in rows]
        summary[key] = sum(values) if None not in values else None
    summary["coverage"] = (summary["delivered"] / summary["total_orders"]
                           if summary["total_orders"] and summary["delivered"] is not None else None)
    for key in ("init_cpu_ms", "cpu_ms", "max_wall_ms"):
        summary["max_" + key.removeprefix("max_")] = max(
            (r[key] for r in rows if r.get(key) is not None), default=None)
    return summary


def validate_source(data):
    ok, errors = validate_bot_source(data.decode("utf-8-sig"))
    if not ok:
        raise ValueError("AST security check failed: " + ", ".join(errors))


def measure(snapshot, path, tag, suite, sc):
    row = dict(scenario=sc["id"], suite=suite, seed=sc["seed"], total_score=0.0,
               error="", failure_type=None, total_orders=len(sc["orders"]) + len(sc["hidden_orders"]),
               recon_total=len(sc["recon_zones"]))
    try:
        res = run_map(snapshot, path, tag)
    except (TimeoutError, RuntimeError) as exc:
        row.update(error=str(type(exc).__name__) + ": " + str(exc), failure_type="controller",
                   max_wall_ms=exc.elapsed_ms if isinstance(exc, TickTimeout) else None)
        return row
    score = res["score"]
    c = score["components"]
    st = score["stats"]
    error = timing_error(res)
    row.update(st)
    row.update(res["order_stats"])
    row.update(total_score=0.0 if error else score["total_score"], error=error,
               failure_type="controller" if error else None, val=c["delivery_value"],
               sla=c["ontime_sla"], eff=c["energy_efficiency"], safe=c["fleet_safety"],
               early=c["early_bonus"], delivered=st["delivered_orders"],
               coverage=st["delivered_orders"] / st["total_orders"], crashes=st["crashed_drones"],
               nfz=st["nfz_violations"], invalid=st["invalid_actions"],
               init_cpu_ms=res["init_cpu_ms"], cpu_ms=res["cpu_total_ms"],
               avg_cpu_ms=res["cpu_total_ms"] / sc["max_ticks"], max_wall_ms=res["max_tick_ms"],
               invalid_samples=res["errors_sample"])
    return row


def evaluate(bot_path, items, tag, cache=None):
    """Use one immutable bot and validated maps. Infrastructure errors abort the report."""
    data = bot_path.read_bytes()
    validate_source(data)
    meta = dict(tag=tag, bot=str(bot_path), controller_sha256=digest(data), engine_fingerprint=ENGINE,
                benchmark_version=VERSION, python_version=sys.version.split()[0], limits_ms=LIMITS,
                platform=platform.platform(), sandboxed=True)
    rows = []
    inputs = {}
    for suite, path in items:
        raw = path.read_bytes()
        sc = json.loads(raw.decode("utf-8-sig"))
        validate(sc, proxy=suite != "public")
        if path.stem != sc["id"] or sc["id"] in inputs:
            raise ValueError(f"Duplicate or mismatched map {path.name}")
        inputs[sc["id"]] = (suite, path, digest(raw), sc)
    if not inputs:
        raise ValueError("Empty suite")
    hits = 0
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / bot_path.name
        snapshot.write_bytes(data)
        for suite, path, sha, sc in inputs.values():
            key = fingerprint([meta, suite, sha])
            entry = cache / (key + ".json") if cache else None
            if entry and entry.is_file():
                saved = json.loads(entry.read_bytes())
                row = saved["row"]
                if saved["key"] != key or saved["checksum"] != fingerprint(row) or row["error"]:
                    raise ValueError(f"Invalid cache entry {key}")
                hits += 1
            else:
                if digest(path.read_bytes()) != sha:
                    raise ValueError(f"Scenario changed before run: {path}")
                row = measure(snapshot, path, tag, suite, sc)
                if digest(path.read_bytes()) != sha:
                    raise ValueError(f"Scenario changed during run: {path}")
                row["scenario_hash"] = sha
                if entry and not row["error"]:
                    entry.parent.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryDirectory(dir=entry.parent) as stage:
                        pending = Path(stage) / entry.name
                        pending.write_text(json.dumps(dict(key=key, row=row, checksum=fingerprint(row))),
                                           encoding="utf-8")
                        pending.replace(entry)
            rows.append(row)
    if (ROOT / "run.py").exists() and engine_hash() != ENGINE:
        raise ValueError("Official implementation changed during the run")
    groups = {name: [r for r in rows if r["suite"] == name] for name, _ in items}
    summary = {k: dict(summarize_suite(v), fingerprint=suite_hash(v)) for k, v in groups.items()}
    return dict(meta, results=rows, summary=summary, suite_fingerprint=suite_hash(rows), cache_hits=hits)


def save(report, directory):
    directory.mkdir(parents=True, exist_ok=True)
    name = "latest_" + report["tag"]
    rows = report["results"]
    fields = dict.fromkeys("scenario suite total_score val sla eff safe early delivered total_orders "
                           "recon_scanned recon_total crashes nfz invalid init_cpu_ms cpu_ms max_wall_ms error".split())
    for row in rows:
        fields.update(dict.fromkeys(row))
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        staged = [Path(tmp) / (name + ext) for ext in (".csv", ".json")]
        with staged[0].open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(fields))
            writer.writeheader()
            writer.writerows(rows)
        staged[1].write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        for p in staged:
            target = directory / p.name
            if target.is_symlink():
                raise ValueError("Redirected report path")
            if target.exists():
                backup = directory / (name + "_" + digest(target.read_bytes()) + p.suffix)
                if not backup.exists():
                    with backup.open("xb") as f:
                        f.write(target.read_bytes())
                elif backup.read_bytes() != target.read_bytes():
                    raise ValueError(f"Archive collision {backup}")
            p.replace(target)


def main():
    parser = argparse.ArgumentParser(description="Benchmark with the official sandbox and score engine.")
    parser.add_argument("--bot", default="submissions/team_bot.py")
    parser.add_argument("--tag", default="")
    parser.add_argument("--suite", choices=("all", "public", "synthetic", "adversarial"), default="all")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "runs")
    parser.add_argument("--cache", type=Path, help="Optional exact-result cache. Omit for live timings.")
    args = parser.parse_args()
    bot = (ROOT / args.bot).resolve()
    tag = args.tag or bot.stem
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", tag):
        parser.error("Unsafe benchmark tag")
    try:
        report = evaluate(bot, list_suite_paths(args.suite, complete=True), tag, args.cache)
        save(report, args.output_dir)
    except (OSError, EOFError, ValueError, KeyError, AttributeError, TypeError, IndexError) as exc:
        print(f"[bench] Input or infrastructure failure: {exc}", file=sys.stderr)
        return 1
    for row in report["results"]:
        print(f"{row['scenario']:<34} {row['total_score']:7.2f}  {row['error']}")
    for name, stats in report["summary"].items():
        print(name, " ".join(f"{k}={stats[k]}" for k in
              ("final", "avg", "min", "worst", "crashes", "nfz", "invalid", "errors", "max_cpu_ms", "max_wall_ms")))
    return int(any(row["error"] for row in report["results"]))


if __name__ == "__main__":
    raise SystemExit(main())
