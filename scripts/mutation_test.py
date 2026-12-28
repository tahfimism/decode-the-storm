"""One environmental factor per run on independent, noncanonical maps."""
import argparse
import copy
import statistics
import tempfile
from pathlib import Path

from m2_common import bench, delta, rate, write
from tools.stress_gen import _default_fleet, build_scenario, validate


def original(seed):
    return build_scenario(f"control_{seed}", "Mutation control", "urban_night", seed,
                          n_nfzs=2, n_surges=2, n_orders=180, hidden_per_recon=12)


def variants(sc):
    for factor in ("budget", "wind", "surge", "pads", "cargo", "deadlines", "decay",
                   "recon", "blackouts", "nfz"):
        v = copy.deepcopy(sc)
        if factor == "budget":
            v["fleet_budget"] -= 180
            v["default_fleet"] = _default_fleet(v["hubs"], v["fleet_budget"])
        elif factor == "wind":
            for w in v["wind_schedule"]:
                for k in ("vx", "vy"):
                    w[k] = round(w[k] * 1.5, 3)
        elif factor == "surge":
            for storm in v["storms"]:
                for surge in storm["surges"]:
                    for key in ("warn_tick", "start_tick", "end_tick"):
                        surge[key] -= 20
        elif factor == "pads":
            for hub in v["hubs"]:
                hub["charge_pads"] = 1
        elif factor == "cargo":
            for o in v["orders"] + v["hidden_orders"]:
                o["weight"] = min(16, round(o["weight"] * 1.4, 1))
        elif factor == "deadlines":
            for o in v["orders"]:
                o["deadline_tick"] = max(o["spawn_tick"]+1, o["deadline_tick"]-12)
            for o in v["hidden_orders"]:
                o["rel_deadline"] -= 12
        elif factor == "decay":
            for o in v["orders"] + v["hidden_orders"]:
                o["decay_rate"] *= 2
        elif factor == "recon":
            for z in v["recon_zones"]:
                z["active_tick"] += 85
        elif factor == "blackouts":
            v["hub_blackouts"] = [dict(id=f"B{i}", hub_id=h["id"], warn_tick=20+50*i,
                                       start_tick=35+50*i, end_tick=95+50*i)
                                  for i, h in enumerate(v["hubs"])]
        elif factor == "nfz":
            for z in v["no_fly_zones"]:
                z["end_tick"] += 55
        changed = [key for key in sc if sc[key] != v[key]]
        validate(v)
        yield factor, v, changed


def run(bot, root, seeds):
    rows = []
    sha = bench.digest(bot.read_bytes())
    for seed in seeds:
        sc = original(seed)
        for factor, v, changed in [("control", sc, [])] + list(variants(sc)):
            # Same ID, including in controller config. Only file contents vary.
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / (sc["id"] + ".json")
                write(path, v)
                report = bench.evaluate(bot, [("mutation", path)], "mutation", root / "cache")
            if report["controller_sha256"] != sha:
                raise ValueError("Controller changed between trials")
            row = report["results"][0]
            if factor == "control":
                base = row
                continue
            changes = {k: delta(base.get(k), row.get(k)) for k in (
                "total_score", "crashes", "nfz", "invalid", "delivered", "total_battery_used",
                "eff", "cpu_ms", "max_wall_ms")}
            fraction = rate(changes["total_score"], base["total_score"])
            rows.append(dict(seed=seed, factor=factor, changed=changed, base=base, mutated=row,
                             delta=changes, percent=100*fraction if fraction is not None else None))
    impacts = {key: statistics.mean(r["delta"]["total_score"] for r in rows if r["factor"] == key)
               for key in sorted({r["factor"] for r in rows})}
    return dict(controller_sha256=sha, engine_fingerprint=bench.ENGINE, benchmark_version=bench.VERSION,
                trials=rows, mean_delta=dict(sorted(impacts.items(), key=lambda pair: pair[1])),
                caveat="Budget includes fleet repair. Wind changes storm motion. Tighter deadlines retain "
                       "expiry ticks. Later recon shortens the scan window. Effects are conditional.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot", type=Path, default=Path("submissions/team_bot.py"))
    parser.add_argument("--seeds", type=int, nargs="+", default=[720001, 720002, 720003])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.bot.resolve(), args.work, args.seeds)
    write(args.out, result)
    print(result["mean_delta"])
    raise SystemExit(int(any(r["base"]["error"] or r["mutated"]["error"] for r in result["trials"])))
