"""Reproduce a scripted QA drill on the original holdout map, outside controller scoring."""
from pathlib import Path
import json
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from skyfleet.engine import SimulationEngine
from skyfleet.helpers import distance, segment_intersects_circle
from skyfleet.validator import validate_fleet_draft
from tools.sweep import make_unseen


def dist(a, b):
    return distance(a["x"], a["y"], b["x"], b["y"])


def drill():
    # This fixture uses the first sweep's worst seed. Select objects by geometry.
    scenario = make_unseen(620019)
    hubs = scenario["hubs"]
    by_id = {h["id"]: h for h in hubs}
    parcel = min(scenario["orders"], key=lambda o: o["spawn_tick"])
    origin = by_id[parcel["hub_id"]]
    outage = scenario["hub_blackouts"][0]
    junction = by_id[outage["hub_id"]]
    recon = scenario["recon_zones"][0]
    launch = min(hubs, key=lambda h: dist(recon, h))
    depot = min(hubs, key=lambda h: dist(parcel, h))
    zone = scenario["no_fly_zones"][0]
    local = min((o for o in scenario["orders"] if o["hub_id"] == junction["id"]
                 and o["weight"] <= 7.5), key=lambda o: o["spawn_tick"])
    draft = [{"drone_class": kind, "home_hub": home["id"]} for kind, home in (
        ("HEAVY", origin), ("RUNNER", junction), ("SCOUT", launch), ("RUNNER", junction))]
    _, errors = validate_fleet_draft(draft, scenario["fleet_budget"], scenario["max_fleet_size"], set(by_id))
    assert not errors, errors
    engine = SimulationEngine(scenario, fleet_draft=draft)
    hauler, courier, scout, reserve = engine.drones
    cfg = engine.get_init_config()
    dock, drop = cfg["hub_dock_radius"], cfg["delivery_radius"]
    route = []
    diverted = False
    handed = False
    for tick in range(engine.max_ticks):
        actions = []

        def act(drone, kind, label, **params):
            actions.append(dict(type=kind, drone_id=drone["id"], debug_label=label, **params))

        def fly(drone, target, label):
            act(drone, "MOVE", label, x=target["x"], y=target["y"])

        def charge(drone, hub):
            act(drone, "CHARGE", "QA recharge", hub_id=hub["id"])

        if tick == parcel["spawn_tick"]:
            act(hauler, "LOAD", "QA line haul", hub_id=origin["id"], order_ids=[parcel["id"]])
        elif hauler["cargo"]:
            if dist(hauler, junction) > dock:
                fly(hauler, junction, "QA transfer inbound")
            else:
                for drone, kind in ((hauler, "UNLOAD"), (courier, "LOAD")):
                    act(drone, kind, "QA same tick relay", hub_id=junction["id"], order_ids=[parcel["id"]])
                handed = True
        elif handed:
            if courier["cargo"]:
                if dist(courier, parcel) <= drop:
                    act(courier, "DELIVER", "QA last mile", order_id=parcel["id"])
                else:
                    fly(courier, parcel, "QA last mile")
            elif dist(courier, depot) > dock:
                fly(courier, depot, "QA return")
            if tick < outage["start_tick"] or tick > outage["end_tick"]:
                charge(hauler, junction)

        if tick >= recon["active_tick"]:
            if not engine.recon_zones[0]["scanned"]:
                fly(scout, recon, "QA recon")
            elif dist(scout, launch) > dock:
                fly(scout, launch, "QA return")

        if tick == local["spawn_tick"]:
            act(reserve, "LOAD", "QA local load", hub_id=junction["id"], order_ids=[local["id"]])
        elif reserve["cargo"]:
            if dist(reserve, local) <= drop:
                act(reserve, "DELIVER", "QA local drop", order_id=local["id"])
            else:
                fly(reserve, local, "QA local trip")
        elif local["spawn_tick"] < tick < zone["start_tick"]:
            if dist(reserve, junction) > dock:
                fly(reserve, junction, "QA return")
            elif tick >= outage["start_tick"]:
                charge(reserve, junction)
        elif tick >= zone["start_tick"]:
            if not diverted:
                assert dist(reserve, junction) <= dock
                assert engine.get_observation()["hubs"][hubs.index(junction)]["power_status"] == "OUTAGE"
                target = next(h for h in hubs if h != junction and segment_intersects_circle(
                    reserve["x"], reserve["y"], h["x"], h["y"], zone["x"], zone["y"], zone["radius"]))
                # Two offsets on the clear side of the direct route.
                dx, dy = target["x"] - reserve["x"], target["y"] - reserve["y"]
                length = math.hypot(dx, dy)
                nx, ny = dy/length, -dx/length
                width = zone["radius"] + 55
                route = [dict(x=reserve["x"]+nx*width+along*dx/length,
                              y=reserve["y"]+ny*width+along*dy/length)
                         for along in (0, length*0.6)] + [target]
                diverted = True
            if route and dist(reserve, route[0]) <= dock:
                route.pop(0)
            if route:
                fly(reserve, route[0], "QA divert around NFZ")
            elif reserve["battery"] < reserve["max_battery"]:
                charge(reserve, target)
        errors = engine.step(actions)
        assert not errors, errors
    replay = engine.get_replay_data(team_name="Scripted QA drill")
    stats = replay["final_score"]["stats"]
    assert not any(stats[k] for k in ("crashed_drones", "invalid_actions", "nfz_violations"))
    assert stats["recon_scanned"] == 1 and stats["ontime_orders"] == 2
    unload = next(e for e in replay["events"] if e["type"] == "UNLOAD")
    frame = replay["frames"][unload["tick"]]
    assert any(d["id"] == courier["id"] and parcel["id"] in d["cargo"] for d in frame["drones"])
    states = [d["status"] for f in replay["frames"] for d in f["drones"] if d["id"] == reserve["id"]]
    assert states.index("NO_POWER") < states.index("CHARGING")
    return replay


if __name__ == "__main__":
    output = ROOT / "runs" / "qa" / "engine_drill.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(drill()), encoding="utf-8")
    print(f"Saved {output.name} (scripted QA only)")
