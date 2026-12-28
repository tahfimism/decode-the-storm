"""Separate theoretical component ceilings from observed operating losses."""
from m2_common import analyze_cli, groups, rate
from skyfleet.helpers import EARLY_BONUS_MAX
from skyfleet.scoring import EFFICIENCY_COVERAGE_THRESHOLD

LIMITS = {"val": 450, "sla": 250, "eff": 175, "safe": 125, "early": EARLY_BONUS_MAX}


def losses(r):
    if r.get("error"):
        return {"failure": r["error"], "gaps": {}, "top": []}
    n, d = r.get("total_orders"), r.get("delivered")
    # Exact integer arithmetic for the official 30% threshold.
    threshold = (3 * n + 9) // 10 if n else None
    gaps = {k: round(limit - r[k], 2) for k, limit in LIMITS.items() if r.get(k) is not None}
    penalties = {}
    for key, cost in (("crashes", 25), ("nfz", 6.25), ("invalid", 0.5)):
        if r.get(key) is not None:
            penalties[key] = r[key] * cost
    safety_loss = None
    if d == 0:
        safety_loss = 125
    elif d and len(penalties) == 3:
        safety_loss = min(125, sum(penalties.values()))
    coverage = rate(d, n)
    factor = min(1, d / max(1, EFFICIENCY_COVERAGE_THRESHOLD*n)) if coverage is not None else None
    return dict(coverage_pct=100*coverage if coverage is not None else None,
                coverage_factor=r.get("coverage_factor", factor), full_coverage_count=threshold,
                remaining=max(0, threshold-d) if threshold and d is not None else None,
                ontime_rate=rate(r.get("ontime_orders"), d), late_rate=rate(r.get("late_orders"), d),
                gaps=gaps, top=sorted(gaps, key=gaps.get, reverse=True)[:3],
                early_utilization=rate(r.get("early"), EARLY_BONUS_MAX),
                battery=r.get("total_battery_used"), work=r.get("useful_work"),
                work_per_battery=r.get("efficiency_raw"),
                battery_per_delivery=rate(r.get("total_battery_used"), d),
                nominal_penalties=penalties, safety_loss=safety_loss, zero_delivery=d == 0,
                recon_rate=rate(r.get("recon_scanned"), r.get("recon_total")),
                critical_rate=rate(r.get("critical_delivered"), r.get("critical_total")),
                perishable_reward_loss=r.get("perishable_reward_loss"),
                hidden_undelivered_value=r.get("hidden_undelivered_value"))


def diagnose(report):
    result = {}
    for name, rows in groups(report).items():
        maps = {r["scenario"]: losses(r) for r in rows}
        gaps = {}
        for k in LIMITS:
            values = [m["gaps"][k] for m in maps.values() if k in m["gaps"]]
            if values:
                gaps[k] = round(sum(values) / len(values), 3)
        result[name] = dict(maps=maps, mean_theoretical_gap=gaps,
                            top=sorted(gaps, key=gaps.get, reverse=True)[:3])
    return dict(controller=report.get("controller_sha256"), suites=result,
                caveat="Component ceilings are theoretical. Reward losses are weighted units. "
                       "Penalties overlap the capped safety loss. Failed maps have no diagnostics.")


if __name__ == "__main__":
    analyze_cli(__doc__, diagnose)
