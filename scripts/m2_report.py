"""Create local M1, M3 and M4 handoffs from verified reports."""
import argparse
from pathlib import Path

from m2_common import bench, groups, read, write
from score_diagnostics import diagnose
from worst_map_analyzer import sensitivity


def recommendations(rows, effects, replay, audits):
    worst = min(rows, key=lambda r: r["total_score"])
    loss = sensitivity(rows)["ranked"][0]["gains"]["25"]["gain"]
    waits = [r for r in replay["incidents"] if r["kind"] == "outage_standby"]
    recommendations = []

    def add(row, finding, action, impact, confidence, complexity):
        cmd = (f"python run.py --bot submissions/team_bot.py --scenario "
               f"synthetic_scenarios/synthetic/{row['scenario']}.json --no-snapshots")
        recommendations.append(dict(priority=len(recommendations)+1, scenario=row["scenario"],
                                    finding=finding, experiment=action, impact=impact,
                                    confidence=confidence, complexity=complexity, reproduce=cmd))

    if waits:
        w = max(waits, key=lambda x: x["end"]-x["start"])
        fact = f"{w['drone']} offline at {w['observed']} from {w['start']} to {w['end']}"
    else:
        fact = f"{worst['expired_orders']} orders expired on the minimum map"
    add(worst, fact, "Rank hubs by power and free pads at predicted arrival. Retain the safe fallback.",
        f"Hypothetical +25 on this map gives +{loss:.2f} synthetic Final", "medium", "medium")
    critical = max(rows, key=lambda r: r["critical_total"] - r["critical_delivered"])
    finding = f"{critical['critical_delivered']}/{critical['critical_total']} critical delivered"
    idle = audits.get(worst["scenario"], {}).get("opportunities", [])
    if idle:
        critical = worst
        o = idle[0]
        finding = (f"{o['drone']} was idle at tick {o['first']} while {o['order']} waited at "
                   f"{o['origin']}. Check relocation and reserve before assuming feasibility.")
    add(critical, finding,
        "Keep one feasible heavy slot for high-value cargo when lighter craft can serve the current job.",
        f"40% heavier demand changed control scores by {effects['cargo']:+.2f} on average", "medium", "medium")
    late = max(rows, key=lambda r: r["late_orders"])
    add(late, f"{late['late_orders']} late deliveries", "Re-evaluate batch order when slack falls below one leg.",
        f"Shorter deadlines changed scores by {effects['deadlines']:+.2f}", "medium", "low")
    perish = max(rows, key=lambda r: r["perishable_reward_loss"])
    points = 450 * perish["perishable_reward_loss"] / perish["total_possible_value"]
    add(perish, f"{perish['perishable_reward_loss']:.1f} weighted reward lost to decay",
        "Delay pickup until departure and test perishable-first drops against the existing route.",
        f"Delivery component ceiling +{points:.2f} at unchanged delivery times and perfect freshness",
        "high for loss, uncertain recovery", "low")
    hidden = max(rows, key=lambda r: r["hidden_total"] - r["hidden_delivered"])
    add(hidden, f"{hidden['hidden_delivered']}/{hidden['hidden_total']} hidden delivered",
        "Reprice jobs at every origin immediately after a scan. Reserve capacity only with positive slack.",
        f"Later activation changed scores by {effects['recon']:+.2f}", "medium", "medium")
    return recommendations


def build(fixed, folder):
    comparison = read(folder / "experiments/1/comparison.json")
    virtual = read(folder / "experiments/1/virtual.json")
    mutations = read(folder / "mutations.json")
    incidents = read(folder / "candidate_incidents.json")
    for obj in (comparison, virtual, mutations):
        if fixed["engine_fingerprint"] != obj["engine_fingerprint"]:
            raise ValueError("Engine mismatch")
    if (fixed["controller_sha256"] != comparison["candidate"]
            or fixed["controller_sha256"] != mutations["controller_sha256"]
            or fixed["controller_sha256"] != virtual["candidate"]["controller_sha256"]
            or bench.suite_hash(fixed["results"]) != comparison["suite_fingerprint"]):
        raise ValueError("Mixed revisions")
    suites = fixed["summary"]
    rows = groups(fixed)["synthetic"]
    worst = min(rows, key=lambda r: r["total_score"])
    if (incidents["scenario"], incidents["score"], incidents["seed"]) != (
            worst["scenario"], worst["total_score"], worst["seed"]):
        raise ValueError("Generate a replay on the corresponding worst map")
    effects = mutations["mean_delta"]
    gaps = diagnose(fixed)["suites"]["synthetic"]["mean_theoretical_gap"]
    tested = read(folder / "experiments/1/candidate.json")
    if (tested["controller_sha256"] != fixed["controller_sha256"]
            or tested["engine_fingerprint"] != fixed["engine_fingerprint"]
            or tested["benchmark_version"] != fixed["benchmark_version"]
            or mutations["benchmark_version"] != fixed["benchmark_version"]
            or bench.suite_hash(tested["results"]) != virtual["suite_fingerprint"]):
        raise ValueError("Incompatible validation evidence")
    validation = bench.summarize_suite(tested["results"])
    audits = {}
    for row in fixed["results"]:
        path = folder / ("audit_" + row["scenario"] + ".json")
        if path.exists():
            audit = read(path)
            if (audit["seed"], audit["scenario"], audit["score"]) != (
                    row["seed"], row["scenario"], row["total_score"]):
                raise ValueError(f"Wrong replay evidence in {path.name}")
            audits[row["scenario"]] = audit
    peaks = bench.summarize_suite(fixed["results"])
    remaining = {key: round(limit-peaks[key], 3) for key, limit in zip(
                 ("max_init_cpu_ms", "max_cpu_ms", "max_wall_ms"), bench.LIMITS)}
    v = virtual["candidate"]
    m1 = (f"On the same {peaks['count']} maps our controller scored {suites['public']['final']:.2f} public, "
          f"{suites['synthetic']['final']:.2f} synthetic and {suites['adversarial']['final']:.2f} adversarial. "
          f"We saw {peaks['crashes']} crashes and {peaks['nfz']} restricted-zone violations. "
          f"Synthetic Final changed {comparison['suites']['synthetic']['delta']['final']:+.2f}, "
          f"while the minimum changed {comparison['suites']['synthetic']['delta']['min']:+.2f}. "
          f"Across {virtual['sets']} simulated sets of seven drawn from {virtual['maps']} local validation maps, "
          f"our median was {v['median']:.2f}. The samples overlap and private results remain unknown.")
    cues = [{k: r[k] for k in ("kind", "start", "end", "drone")} for r in incidents["incidents"]
            if r["kind"] in ("scan", "outage_standby", "storm", "nfz", "early_crash", "waiting_pad")]
    return dict(version=fixed["tag"], controller_sha256=fixed["controller_sha256"],
                suite_fingerprint=fixed["suite_fingerprint"], engine_fingerprint=fixed["engine_fingerprint"],
                fixed=suites, validation=validation, virtual_p10=v["p10"], virtual_median=v["median"],
                worst=worst["scenario"], environmental_effects=effects, most_damaging=min(effects, key=effects.get),
                mean_theoretical_gaps=gaps, improvements=comparison["improvements"],
                regressions=comparison["regressions"], runtime_headroom_ms=remaining,
                recommendation=comparison["recommendation"], reasons=comparison["reasons"],
                M1=m1, M3=recommendations(rows, effects, incidents, audits), dispatch=audits,
                M4=dict(seed=incidents["seed"], scenario=incidents["scenario"], cues=cues,
                        pair=[str(folder / (name+"_relay.json")) for name in ("base", "candidate")]),
                limits="Environmental effects describe modified maps, never expected controller gains. "
                       "No isolated algorithm changes were supplied. Prioritize the worst map before tuning averages.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = build(read(args.report), args.work)
    if args.out:
        write(args.out, result)
    print(result["M1"])
    print(result["recommendation"], result["reasons"], result["runtime_headroom_ms"])
    for row in result["M3"]:
        print(row["priority"], row["scenario"], row["finding"], row["impact"])
    print(result["M4"]["pair"])
