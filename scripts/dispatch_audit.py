"""Find heavy dispatch opportunities and estimate early bonus limits from real replays."""
import argparse
import math
from collections import defaultdict
from pathlib import Path

from m2_common import read, write
from skyfleet.helpers import (DELIVERY_RADIUS, DRONE_SPECS, EARLY_BONUS_MAX,
                              HUB_DOCK_RADIUS, WIND_DRIFT_FACTOR)
from skyfleet.scoring import PRIORITY_WEIGHTS


def dist(a, b):
    return math.hypot(a["x"]-b["x"], a["y"]-b["y"])


def audit(sc, replay):
    if sc["id"] != replay["scenario_id"] or sc["seed"] != replay["seed"]:
        raise ValueError("Different replay map")
    orders = {o["id"]: o for o in sc["orders"] + sc["hidden_orders"]}
    hubs = {h["id"]: h for h in sc["hubs"]}
    delivered = {e["order_id"]: e for e in replay["events"] if e["type"] == "DELIVERY"}
    value = {oid: o["base_reward"] * PRIORITY_WEIGHTS[o["priority"]] for oid, o in orders.items()}
    total = sum(value.values())
    heavy = {oid for oid, o in orders.items()
             if o["priority"] == "CRITICAL" and o["weight"] > DRONE_SPECS["RUNNER"]["max_payload"]}
    missed = heavy - delivered.keys()
    speed = DRONE_SPECS["HEAVY"]["max_speed"] + WIND_DRIFT_FACTOR * max(
        math.hypot(w["vx"], w["vy"]) for w in sc["wind_schedule"])
    opportunities = {}
    intervals = defaultdict(list)
    spans = {}
    pad_ticks = 0
    for frame in replay["frames"]:
        t = frame["tick"]
        waiting = []
        for o in frame["orders"]:
            spans[o["id"]] = (o["spawn_tick"], o["deadline_tick"])
            if o["id"] in missed and o["status"] == "AVAILABLE":
                waiting.append(o)
        for drone in frame["drones"]:
            pad_ticks += drone["status"] == "WAITING_PAD"
            if (drone["drone_class"] != "HEAVY" or drone["status"] != "DOCKED"
                    or drone["cargo"] or drone["battery"] < 0.8*drone["max_battery"]):
                continue
            for o in waiting:
                hub = hubs[o["hub_id"]]
                to_hub = max(0, dist(drone, hub)-HUB_DOCK_RADIUS-0.1)
                to_goal = max(0, dist(hub, o)-HUB_DOCK_RADIUS-DELIVERY_RADIUS)
                # Earliest possible pickup next tick, then a dedicated delivery tick.
                earliest = t+2+math.ceil(to_hub/speed)+math.ceil(to_goal/speed)
                if earliest > o["deadline_tick"] or earliest >= sc["max_ticks"]:
                    continue
                key = (o["id"], drone["id"])
                intervals[key].append(t)
                if key not in opportunities:
                    opportunities[key] = dict(order=o["id"], drone=drone["id"], first=t,
                        origin=hub["id"], same_hub=dist(drone, hub) <= HUB_DOCK_RADIUS,
                        battery=drone["battery"], optimistic_arrival=earliest, deadline=o["deadline_tick"],
                        delivery_sla_ceiling=round(700*value[o["id"]]/total, 2))
    for key, ticks in intervals.items():
        opportunities[key].update(last=ticks[-1], ticks=ticks)
    # Hold freshness and other jobs fixed. This measures direct bonus sensitivity only.
    eligible = []
    for oid, e in delivered.items():
        if e["priority"] == "STANDARD" or not e["ontime"] or oid not in spans:
            continue
        spawn, deadline = spans[oid]
        span = max(1, deadline-spawn)
        early = max(spawn, e["tick"]-5)
        gain = EARLY_BONUS_MAX * value[oid] * e["freshness"] * (e["tick"]-early) / span / total
        eligible.append(dict(order=oid, drone=e["drone_id"], tick=e["tick"], gain=round(gain, 4)))
    return dict(scenario=sc["id"], seed=sc["seed"], score=replay["final_score"]["total_score"],
                heavy_critical=len(heavy), heavy_critical_delivered=len(heavy.intersection(delivered)),
                waiting_pad_drone_ticks=pad_ticks, missed_with_idle_heavy=len({k[0] for k in opportunities}),
                opportunities=sorted(opportunities.values(), key=lambda r: -r["delivery_sla_ceiling"]),
                bonus_top_five=sorted(eligible, key=lambda r: -r["gain"])[:5],
                hypothetical_earlier_bonus_delta=round(sum(r["gain"] for r in eligible), 3),
                caveat="Optimistic travel ignores hazards, reserve, competing jobs and actual wind direction. "
                       "Screened cases need route simulation. Upper bounds overlap and must not be summed. "
                       "Bonus assumes all observed eligible deliveries up to five ticks earlier at fixed "
                       "replay freshness, with unchanged deadlines and no effects on other orders.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("replay", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = audit(read(args.scenario), read(args.replay))
    write(args.out, report)
    print({k: v for k, v in report.items() if k not in ("opportunities", "bonus_top_five", "caveat")})
