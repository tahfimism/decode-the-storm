"""Simulate paired seven-map private proxies. No competition data is used."""
import argparse
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from m2_common import bench, delta, final, matched, read, write
from tools.stress_gen import make_synthetic_suite, validate

POOLS = {"development": (710000, 3), "validation": (810000, 2), "holdout": (910000, 1)}


def vary_layout(sc):
    """Vary hub geometry and IDs while preserving each archetype's hub roles."""
    rng = random.Random(sc["seed"])
    mapping = {}
    for hub in sc["hubs"]:
        old = hub["id"]
        mapping[old] = hub["id"] = f"Depot-{len(mapping)}-{rng.randrange(100, 1000)}"
        for axis in ("x", "y"):
            hub[axis] += rng.randint(-38, 38)
    for order in sc["orders"] + sc["hidden_orders"]:
        for field in ("hub_id", "origin_hub_id"):
            order[field] = mapping[order[field]]
    for drone in sc["default_fleet"]:
        drone["home_hub"] = mapping[drone["home_hub"]]
    for blackout in sc["hub_blackouts"]:
        blackout["hub_id"] = mapping[blackout["hub_id"]]


def generate_pool(root):
    manifest = {}
    identities = set()
    for pool, (start, rounds) in POOLS.items():
        maps = []
        for i in range(rounds):
            for sc in make_synthetic_suite(start + 10 * i):
                archetype = sc["id"]
                sc["id"] += "_" + str(sc["seed"])
                vary_layout(sc)
                validate(sc)
                identity = bench.fingerprint({k: v for k, v in sc.items()
                                              if k not in ("id", "seed", "name", "description")})
                if identity in identities:
                    raise ValueError("Repeated scenario content across pools")
                identities.add(identity)
                path = root / pool / (sc["id"] + ".json")
                write(path, sc)
                maps.append(dict(archetype=archetype, seed=sc["seed"], scenario=sc["id"],
                                 scenario_hash=bench.digest(path.read_bytes()), suite=pool))
        manifest[pool] = dict(maps=maps, fingerprint=bench.suite_hash(maps))
    write(root / "manifest.json", manifest)
    return manifest


def sample_sets(archetypes, count, seed):
    rng = random.Random(seed)
    bins = defaultdict(list)
    for i, name in enumerate(archetypes):
        bins[name].append(i)
    if len(bins) < 7 or count < 1:
        raise ValueError("Need seven distinct archetypes and a positive sample count")
    return [[rng.choice(bins[k]) for k in rng.sample(sorted(bins), 7)] for _ in range(count)]


def percentile(values, p):
    ordered = sorted(values)
    index = (len(ordered) - 1) * p / 100
    lo = int(index)
    return round(ordered[lo] + (index - lo) * (ordered[min(lo+1, len(ordered)-1)] - ordered[lo]), 4)


def stats(values):
    return dict(mean=statistics.mean(values), median=statistics.median(values),
                stddev=statistics.pstdev(values), minimum=min(values), maximum=max(values),
                **{f"p{k}": percentile(values, k) for k in (5, 10, 25, 50, 75, 90, 95)})


def bootstrap(differences, seed, draws=2000):
    rng = random.Random(seed)
    means = [statistics.mean(rng.choices(differences, k=len(differences))) for _ in range(draws)]
    return [percentile(means, q) for q in (2.5, 97.5)]


def simulate(a, b, maps, seed=1129, count=1000, low=500):
    pairs = matched(a, b)
    if bench.suite_hash(maps) != a["suite_fingerprint"]:
        raise ValueError("Pool changed")
    kinds = {m["scenario"]: m["archetype"] for m in maps}
    names = [kinds[x["scenario"]] for x, _ in pairs]
    sets = sample_sets(names, count, seed)
    result = dict(scope="Simulated local proxy only", seed=seed, sets=count, maps=len(pairs),
                  suite_fingerprint=a["suite_fingerprint"], engine_fingerprint=a["engine_fingerprint"],
                  sample_hash=bench.fingerprint(sets), low_threshold=low)
    scores = []
    for side, report in enumerate((a, b)):
        rows = [pair[side] for pair in pairs]
        totals = [r["total_score"] for r in rows]
        values = [final([totals[i] for i in ids]) for ids in sets]
        scores.append(values)
        minima = Counter(names[min(ids, key=totals.__getitem__)] for ids in sets)
        rates = {}
        for key in ("crashes", "nfz", "invalid"):
            observed = [r[key] for r in rows if r.get(key) is not None]
            rates[key] = sum(v > 0 for v in observed) / len(observed) if observed else None
        result[("base", "candidate")[side]] = dict(
            **stats(values), controller_sha256=report["controller_sha256"],
            worst=rows[totals.index(min(totals))]["scenario"], worst_score=min(totals),
            minimum_counts=dict(minima.most_common()), low_set_rate=sum(v < low for v in values)/count,
            failure_rate=sum(bool(r["error"]) for r in rows)/len(rows), observed_map_incident_rates=rates)
    gains = [delta(x, y) for x, y in zip(*scores)]
    diffs = [delta(x["total_score"], y["total_score"]) for x, y in pairs]
    worst = min(range(len(diffs)), key=diffs.__getitem__)
    result["paired"] = dict(**stats(gains), win=sum(g > 0 for g in gains)/count,
                            tie=gains.count(0)/count, loss=sum(g < 0 for g in gains)/count,
                            largest_regression=(dict(scenario=pairs[worst][0]["scenario"], delta=diffs[worst])
                                                if diffs[worst] < 0 else None),
                            scenario_mean_delta=statistics.mean(diffs),
                            scenario_mean_delta_ci95=bootstrap(diffs, seed))
    return result


def evaluate_pool(root, pool, maps, bot):
    items = [(pool, root / pool / (m["scenario"] + ".json")) for m in maps]
    report = bench.evaluate(bot.resolve(), items, pool, root / "cache")
    if report["suite_fingerprint"] != bench.suite_hash(maps):
        raise ValueError("Pool contents changed")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=Path("bot.py"))
    parser.add_argument("--candidate", type=Path, default=Path("submissions/team_bot.py"))
    parser.add_argument("--pool", choices=list(POOLS), default="development")
    parser.add_argument("--release-holdout", action="store_true", help="Explicit one-time final evaluation")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=1129)
    parser.add_argument("--sets", type=int, default=1000)
    parser.add_argument("--low", type=float, default=500)
    args = parser.parse_args()
    maps = generate_pool(args.work)[args.pool]["maps"]
    if args.pool == "holdout":
        if not args.release_holdout:
            parser.error("Holdout reserved for final verification")
        (args.work / "holdout.used").touch(exist_ok=False)
    reports = []
    for slot, bot in (("base", args.base), ("candidate", args.candidate)):
        report = evaluate_pool(args.work, args.pool, maps, bot)
        reports.append(report)
        write(args.out / (slot + ".json"), report)
        print(slot, report["summary"], "cached", report["cache_hits"], flush=True)
    result = simulate(*reports, maps, args.seed, args.sets, args.low)
    write(args.out / "virtual.json", result)
    print(result["paired"])


if __name__ == "__main__":
    main()
