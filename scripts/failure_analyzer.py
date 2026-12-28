"""Viewer v2 triage. Labels identify observations separately from hypotheses."""
import math
from collections import Counter, defaultdict

from m2_common import analyze_cli
from skyfleet.helpers import DIST_DRAIN_COEFF, HUB_DOCK_RADIUS, segment_intersects_circle


def distance(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def analyze(replay):
    frames = replay["frames"]
    if [f["tick"] for f in frames] != list(range(replay["max_ticks"])):
        raise ValueError("Incomplete or out-of-order frames")
    events = defaultdict(list)
    for event in replay["events"]:
        events[event["tick"]].append(event)
    histories = defaultdict(list)
    incidents = []
    streaks = {}
    last_invalid = 0
    scenario = replay["scenario_id"]
    for frame in frames:
        t = frame["tick"]
        drones = {d["id"]: d for d in frame["drones"]}
        orders = {o["id"]: o for o in frame["orders"]}
        hubs = {h["id"]: h for h in frame["hubs"]}

        def flag(kind, drone, fact, inference, suggestion, confidence="medium", key=""):
            d = drone or {}
            identity = (kind, d.get("id"), key)
            last = streaks.get(identity)
            if last and last["end"] == t-1:
                last["end"] = t
                last["last_battery"] = d.get("battery")
                return
            history = histories.get(d.get("id"), [])
            previous = history[-1] if history else {}
            entry = dict(scenario=scenario, kind=kind, drone=d.get("id"), start=t, end=t,
                         position=[d["x"], d["y"]] if d else None, battery=d.get("battery"),
                         cargo=d.get("cargo"), prior_battery=previous.get("battery"),
                         prior_cargo=previous.get("cargo"), observed=fact, hypothesis=inference,
                         confidence=confidence, investigate=suggestion, wind=frame["wind"],
                         outages=[k for k, h in hubs.items() if h["power_status"] == "OUTAGE"],
                         active_nfz=[z["id"] for z in frame["no_fly_zones"] if z["status"] == "ACTIVE"],
                         nearby_storms=[s["id"] for s in frame["storms"]
                                        if d and distance(d, s) <= s["radius"] + 45])
            streaks[identity] = entry
            incidents.append(entry)

        for e in events[t]:
            d = drones.get(e.get("drone_id"))
            if e["type"] == "CRASH":
                flag("early_crash" if t < 60 else "crash", d, e, "Battery exhausted or drain exceeded charge",
                     "Trace the last safe return decision and previous cargo", "high")
            elif e["type"] == "NFZ_VIOLATION":
                flag("nfz", d, e, "Entered or stayed in a restricted area", "Check segment and activation tick",
                     "high", e.get("nfz_id"))
            elif e["type"] == "DELIVERY" and not e["ontime"]:
                flag("late_delivery", d, e, "Grace delivery lost SLA", "Recheck batch order and slack",
                     "high", e["order_id"])
            elif e["type"] == "RECON_SCAN":
                flag("scan", d, e, "Hidden orders became available", "Check immediate assignment", "high")
        for zone in frame["recon_zones"]:
            if not zone["scanned"] and t >= zone["active_tick"] + 20:
                flag("late_recon", None, zone, "Zone open for 20+ ticks", "Test earlier scout dispatch",
                     "medium", zone["id"])
        invalid = frame["stats"]["invalid_actions"]
        if invalid > last_invalid:
            flag("invalid_action", None, dict(increase=invalid-last_invalid),
                 "Replay exposes an aggregate counter", "Use benchmark invalid_samples for action errors")
        last_invalid = invalid
        prior_orders = frames[t-1]["orders"] if t else []
        for order in prior_orders:
            if order["expire_tick"] < t or order["deadline_tick"] == t-1:
                expired = order["expire_tick"] < t
                flag("expired_onboard" if expired and order["assigned_drone"] else
                     "expired_waiting" if expired else "missed_deadline",
                     drones.get(order["assigned_drone"]), order, "Order still active on its last eligible tick",
                     "Review dispatch feasibility and competing demand", "high", order["id"])
        for name, d in drones.items():
            if d["crashed"]:
                continue
            history = histories[name]
            prev = history[-1] if history else None
            h = min(replay["hubs"], key=lambda hub: distance(d, hub))
            gap = max(0, distance(d, h) - HUB_DOCK_RADIUS)
            status = d["status"]
            if status in ("WAITING_PAD", "NO_POWER"):
                flag(status.lower(), d, dict(hub=h["id"], status=status), "Charging request blocked",
                     "Estimate pad availability at arrival", "high", h["id"])
            if status == "DOCKED" and hubs[h["id"]]["power_status"] == "OUTAGE":
                flag("outage_standby", d, h["id"], "Possibly waiting for restoration",
                     "Compare remaining battery with alternate hub routes", "low", h["id"])
            if status in ("HOVER", "DOCKED"):
                flag(status.lower(), d, status, "Possible idle capacity", "Check reachable unassigned work", "low")
            if gap * DIST_DRAIN_COEFF > d["battery"] + 0.2:
                flag("return_risk", d, dict(nearest=h["id"], distance_to_dock=round(gap, 2)),
                     "Distance drain alone exceeds reserve for a direct return",
                     "Inspect rescue route and energy margin", "high")
            if prev and status == "MOVING":
                if len(d["cargo"]) == 1 and d["cargo"][0] in orders:
                    target = orders[d["cargo"][0]]
                    for z in frame["no_fly_zones"]:
                        circle = z["x"], z["y"], z["radius"]
                        if (z["status"] == "ACTIVE" and segment_intersects_circle(
                                prev["x"], prev["y"], target["x"], target["y"], *circle)
                                and not segment_intersects_circle(prev["x"], prev["y"], d["x"], d["y"], *circle)
                                and not segment_intersects_circle(d["x"], d["y"], target["x"], target["y"], *circle)):
                            flag("cleared_route", d, dict(order=target["id"], nfz=z["id"]),
                                 "One movement cleared the obstructed line to the only parcel destination",
                                 "Compare the actual path with a straight line in Viewer v2", "medium", target["id"])
                storms = [s["id"] for s in frame["storms"] if segment_intersects_circle(
                    prev["x"], prev["y"], d["x"], d["y"], s["x"], s["y"], s["radius"])]
                if storms:
                    flag("storm", d, storms, "Rounded movement intersects a storm",
                         "Recheck predicted storm radius and drain")
                if len(history) >= 2 and history[-2]["status"] == prev["status"] == "MOVING":
                    if distance(history[-2], d) < 8 and distance(prev, d) > 15:
                        flag("oscillation", d, "A-B-A within 8 units", "Alternating steering",
                             "Check opposite tangent choices", "low")
                if len(history) >= 6 and all(p["status"] == "MOVING" for p in history[-6:]):
                    if distance(history[-6], d) < 20 and max(distance(d, p) for p in history[-5:]) > 40:
                        flag("loop", d, "Six-tick return to within 20 units", "Possible route loop",
                             "Inspect waypoint progress", "low")
                if (not gap and distance(prev, h) > HUB_DOCK_RADIUS and not d["cargo"]
                        and d["battery"] > 0.7*d["max_battery"]):
                    flag("empty_return", d, h["id"], "High-charge arrival may be repositioning",
                         "Check waiting order value at destination", "low")
            history.append(d)
    thresholds = {"hover": 4, "docked": 10}
    incidents = [r for r in incidents if r["end"]-r["start"]+1 >= thresholds.get(r["kind"], 1)]
    return dict(scenario=scenario, seed=replay["seed"], score=replay["final_score"]["total_score"],
                counts=dict(Counter(r["kind"] for r in incidents)), incidents=incidents,
                utilization={name: dict(Counter(d["status"] for d in rows)) for name, rows in histories.items()},
                limitations="Start-frame telemetry. Invalid actions lack drone IDs. Hover >=4 and docked >=10 "
                            "are screening thresholds. Routing hypotheses need manual replay review.")


if __name__ == "__main__":
    analyze_cli(__doc__, analyze)
