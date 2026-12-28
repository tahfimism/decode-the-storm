#!/usr/bin/env python3
"""Run reproducible holdout maps in the official sandbox and keep the worst case.

python tools/sweep.py --bot submissions/team_bot.py --seeds 30 --base-seed 620000
Each seed determines its own layout, hazard schedule and demand. A failed map
counts as zero. Use --strict to also fail on safety or performance warnings.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import multiprocessing
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import run
from skyfleet.scoring import aggregate_round_scores
from skyfleet.security import validate_bot_source
from tools.bench import timing_error
from tools.stress_gen import build_scenario

SPIKE_MS = 100
WAIT_TICKS = 5  # QA warning threshold, not an engine rule.


def make_unseen(seed: int) -> dict:
    rng = random.Random(seed)
    # Stratification keeps every consecutive six seeds balanced. The controller
    # sees neither a fixed hub numbering scheme nor the public layouts.
    profiles = [
        ("valley", dict(n_recon=0, heavy_bursts=True, heavy_prob=0.38)),
        ("coastal_gale", dict(max_wind=24, n_storms=3, n_nfzs=3, overlap_nfzs=True)),
        ("urban_night", dict(perish_prob=0.68, crit_prob=0.4, tight_deadline_mult=0.8)),
        ("mountain_frontier", dict(spoke_relay=True, relay_prob=0.55, heavy_bursts=True)),
        ("archipelago", dict(late_recon=True, n_recon=2, hidden_per_recon=12, max_wind=22)),
        ("urban_night", dict(max_wind=20, n_storms=3, n_nfzs=2, heavy_bursts=True)),
    ]
    kind = seed % len(profiles)
    biome, options = profiles[kind]
    spokes = rng.choice((3, 4))
    angle = rng.random() * math.tau
    hubs = []
    if options.get("spoke_relay"):
        hubs.append(("J", "Junction", 500, 500, 1))
    for i in range(spokes):
        a = angle + i * math.tau / spokes + rng.uniform(-0.15, 0.15)
        r = rng.randint(285, 365)
        code = chr(65 + i) + str(rng.randrange(10, 100))
        pads = 1 if kind == 5 or i == 0 else rng.randint(1, 3)
        hubs.append((code, f"Depot {code}", round(500 + r * math.cos(a)),
                     round(500 + r * math.sin(a)), pads))
    first = rng.randint(20, 45)
    if kind != 0:
        options["blackout_plan"] = [(i % len(hubs), first + 45 * i, rng.randint(46, 62))
                                    for i in range(4 if kind == 5 else 3)]
    return build_scenario(
        f"unseen_{seed}_{biome}", f"Holdout {seed} / {biome}", biome, seed,
        budget=rng.randint(680, 750 if kind in (0, 5) else 1000),
        hub_specs=hubs, n_orders=rng.randint(145, 205), n_surges=2, **options,
    )


def blocked_spells(replay: dict) -> list[dict]:
    """Separate blocked charging requests from standby at unpowered hubs."""
    active, spells = {}, []
    for frame in replay["frames"]:
        offline = {h["id"] for h in frame["hubs"] if h["power_status"] == "OUTAGE"}
        for drone in frame["drones"]:
            status = drone["status"]
            if status == "DOCKED" and offline and drone["battery"] < drone["max_battery"]:
                status = "OUTAGE_STANDBY"
            if status not in ("WAITING_PAD", "NO_POWER", "OUTAGE_STANDBY"):
                continue
            hub = min(replay["hubs"], key=lambda h: math.hypot(
                drone["x"] - h["x"], drone["y"] - h["y"]))
            if status == "OUTAGE_STANDBY" and hub["id"] not in offline:
                continue
            key = drone["id"], hub["id"], status
            tick = frame["tick"]
            if key not in active or active[key]["end"] != tick - 1:
                active[key] = dict(drone=key[0], hub=key[1], status=status, start=tick,
                                   battery_pct=round(100*drone["battery"]/drone["max_battery"], 1))
                spells.append(active[key])
            active[key].update(end=tick, ticks=tick - active[key]["start"] + 1)
    return spells


def longest_block(spells):
    """A drone may go from waiting to outage and back without getting power."""
    streaks = {}
    longest = 0
    for s in spells:
        key = s["drone"], s["hub"]
        end, length = streaks.get(key, (-2, 0))
        length = s["ticks"] + (length if end + 1 == s["start"] else 0)
        streaks[key] = s["end"], length
        longest = max(longest, length)
    return longest


def handoffs(replay):
    """Only count orders actually picked up by a different drone on the same tick."""
    transfers = []
    for event in replay["events"]:
        if event["type"] != "UNLOAD":
            continue
        frame = replay["frames"][event["tick"]]
        for d in frame["drones"]:
            for order in event["order_ids"]:
                if order in d["cargo"] and d["id"] != event["drone_id"]:
                    transfers.append(dict(tick=event["tick"], order=order, sender=event["drone_id"],
                                          receiver=d["id"], hub=event["hub_id"]))
    return transfers


def _measure(bot, scenario, progress):
    cls, _, module, load_ms = run._load_controller_class(bot, sandboxed=True, suppress_output=True)
    cpu = []

    class Profiled:
        def __init__(self, config):
            self.controller = cls(config)
            if hasattr(self.controller, "select_fleet"):
                self.select_fleet = self.controller.select_fleet

        def decide(self, state):
            progress.value = time.perf_counter()
            start = time.process_time_ns()
            try:
                return self.controller.decide(state)
            finally:
                cpu.append((time.process_time_ns() - start) / 1e6)
                progress.value = -1

    result = run._run_single_scenario(
        Profiled, scenario, record_replay=True, bot_mod=module,
        load_cpu_ms=load_ms, suppress_output=True,
    )
    error = timing_error(result)
    replay = result["replay"]
    score = result["score"]
    stats = score["stats"]
    spells = blocked_spells(replay)
    peak = max(cpu)
    row = dict(
        score=0.0 if error else score["total_score"], error=error,
        handoffs=handoffs(replay), recon=stats["recon_scanned"], zones=stats["recon_total"],
        delivered=stats["delivered_orders"], orders=stats["total_orders"],
        crashes=stats["crashed_drones"], nfz=stats["nfz_violations"],
        invalid=stats["invalid_actions"], init_cpu_ms=result["init_cpu_ms"],
        cpu_ms=result["cpu_total_ms"], max_wall_ms=result["max_tick_ms"],
        peak_cpu_ms=round(peak, 3), peak_tick=cpu.index(peak),
        spikes=[i for i, ms in enumerate(cpu) if ms > SPIKE_MS],
        waits=spells, blocked_max=longest_block(spells),
        blocked_at_end=sum(s["end"] == replay["max_ticks"]-1 for s in spells),
        invalid_samples=result["errors_sample"],
        incidents=[e for e in replay["events"] if e["type"] in ("CRASH", "NFZ_VIOLATION")],
    )
    for reason, field in (("WAITING_PAD", "pad"), ("NO_POWER", "outage"), ("OUTAGE_STANDBY", "standby")):
        lengths = [s["ticks"] for s in spells if s["status"] == reason]
        row[field + "_ticks"] = sum(lengths)
        row[field + "_max"] = max(lengths, default=0)
    return row


def _worker(bot, scenario, progress, writer):
    try:
        writer.send(_measure(bot, scenario, progress))
    except Exception as exc:
        writer.send(dict(score=0.0, error=f"{type(exc).__name__}: {exc}"))
    finally:
        writer.close()


def profile(bot, scenario):
    # Keep a bad draft, stuck tick or import error from hiding the other seeds.
    ctx = multiprocessing.get_context("spawn")
    progress = ctx.RawValue("d", 0)
    reader, writer = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_worker, args=(bot, scenario, progress, writer))
    proc.start()
    writer.close()
    started = time.perf_counter()
    try:
        while not reader.poll(0.05):
            tick = progress.value
            now = time.perf_counter()
            if tick > 0 and (now - tick) * 1000 > run.MAX_TICK_WALL_MS:
                return dict(score=0.0, error="Tick timeout", max_wall_ms=round((now - tick)*1000, 3))
            if tick == 0 and now - started > 60:
                return dict(score=0.0, error="Startup stalled for 60 seconds")
        return reader.recv()
    except EOFError:
        return dict(score=0.0, error="Worker stopped without returning a score")
    finally:
        reader.close()
        proc.join(0.1)
        if proc.is_alive():
            proc.terminate()
            proc.join()
        proc.close()


def summarize(rows):
    worst = min(rows, key=lambda r: (r["score"], r["seed"]))
    summary = aggregate_round_scores([r["score"] for r in rows])
    summary.update(count=len(rows), worst=worst["scenario"], worst_seed=worst["seed"],
                   errors=sum(bool(r["error"]) for r in rows),
                   spikes=sum(len(r.get("spikes", [])) for r in rows))
    summary["handoffs"] = sum(len(r.get("handoffs", [])) for r in rows)
    for field in ("crashes", "nfz", "invalid", "pad_ticks", "outage_ticks", "standby_ticks",
                  "blocked_at_end", "recon", "zones"):
        summary[field] = sum(r.get(field, 0) for r in rows)
    for field in ("init_cpu_ms", "cpu_ms", "peak_cpu_ms", "max_wall_ms", "pad_max", "outage_max",
                  "standby_max", "blocked_max"):
        summary[field] = max(r.get(field, 0) for r in rows)
    return summary


def ablate(bot, scenario):
    """Vary environmental factors in temporary copies. Exclude these runs from scoring."""
    fields = [k for k in ("no_fly_zones", "hub_blackouts", "storms") if scenario[k]]
    variants = [[field] for field in fields]
    if len(fields) > 1:
        variants.append(fields)
    results = []
    for disabled in variants:
        path = bot.parent / "variant.json"
        path.write_text(json.dumps({**scenario, **{k: [] for k in disabled}}), encoding="utf-8")
        row = profile(bot, path)
        results.append({"removed": disabled, **{k: row.get(k) for k in
                        ("score", "delivered", "crashes", "nfz", "invalid", "error")}})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot", default="submissions/team_bot.py")
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--base-seed", type=int, default=620000)
    parser.add_argument("--out", type=Path, default=ROOT / "runs" / "qa")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--ablate-worst", action="store_true", help="Retest the worst map without each hazard")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds must be positive")
    bot = ROOT / args.bot
    if not bot.is_file():
        parser.error(f"Bot not found: {bot}")
    data = bot.read_bytes()
    ok, errors = validate_bot_source(data.decode("utf-8-sig"))
    if not ok:
        parser.error("AST validation failed: " + ", ".join(errors))
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        snapshot = Path(temp) / bot.name
        snapshot.write_bytes(data)
        for seed in range(args.base_seed, args.base_seed + args.seeds):
            sc = make_unseen(seed)
            path = Path(temp) / (sc["id"] + ".json")
            path.write_text(json.dumps(sc), encoding="utf-8")
            row = dict(seed=seed, scenario=sc["id"], budget=sc["fleet_budget"], **profile(snapshot, path))
            rows.append(row)
            warnings = [f"{k}={row[k]}" for k in ("crashes", "nfz", "invalid", "spikes", "error") if row.get(k)]
            warnings += [f"{k}={row[k]}" for k in ("pad_max", "outage_max", "blocked_max") if row.get(k, 0) >= WAIT_TICKS]
            print(f"{sc['id']:<36} {row['score']:7.2f}  {' '.join(warnings)}", flush=True)

        summary = summarize(rows)
        worst = make_unseen(summary["worst_seed"])
        controls = ablate(snapshot, worst) if args.ablate_worst else []
    report = dict(bot=bot.name, sha256=hashlib.sha256(data).hexdigest(), summary=summary,
                  worst_map_ablations=controls,
                  prefixes={n: summarize(rows[:n]) for n in (15, 25) if len(rows) >= n}, results=rows)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, obj in (("sweep", report), ("worst_scenario", worst)):
        (args.out / f"{name}.json").write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    columns = ("seed scenario budget score delivered orders crashes nfz invalid recon zones pad_ticks pad_max "
               "standby_ticks standby_max "
               "outage_ticks outage_max blocked_max blocked_at_end init_cpu_ms cpu_ms peak_cpu_ms "
               "peak_tick max_wall_ms error").split()
    with (args.out / "sweep.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print(f"FINAL (0.70*Avg + 0.30*Min) = {summary['final_score']:.2f}")
    print(json.dumps(summary, indent=2))
    print(f"Worst map saved to {args.out / 'worst_scenario.json'}")
    flagged = any(summary[k] for k in ("crashes", "nfz", "invalid", "spikes"))
    flagged |= summary["blocked_max"] >= WAIT_TICKS or summary["blocked_at_end"] > 0
    return int(bool(summary["errors"]) or any(r["error"] for r in controls) or (args.strict and flagged))


if __name__ == "__main__":
    raise SystemExit(main())
