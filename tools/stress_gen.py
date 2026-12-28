#!/usr/bin/env python3
"""Private-proxy scenario generator matching exact Decode the Storm v2.1 JSON schema.

Creates engine-valid scenarios under:
  - synthetic_scenarios/synthetic/   (10 private-proxy archetypes)
  - synthetic_scenarios/adversarial/ (3 stress maps)

Never modifies scenarios/ or removes user-created maps.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


sys.path.insert(0, str(ROOT))
from skyfleet.engine import SimulationEngine
from skyfleet.helpers import DRONE_SPECS
from skyfleet.scoring import PRIORITY_WEIGHTS
from skyfleet.validator import validate_fleet_draft


def _default_fleet(hubs: list[dict[str, Any]], budget: int, max_size: int = 14) -> list[dict[str, str]]:
    costs = {"SCOUT": 80, "RUNNER": 110, "HEAVY": 150}
    pattern = ["SCOUT", "RUNNER", "HEAVY"]
    out: list[dict[str, str]] = []
    spent = 0
    idx = 0
    while len(out) < max_size:
        dc = pattern[idx % 3]
        if spent + costs[dc] <= budget:
            out.append({"drone_class": dc, "home_hub": hubs[idx % len(hubs)]["id"]})
            spent += costs[dc]
            idx += 1
        elif spent + costs["SCOUT"] <= budget:
            out.append({"drone_class": "SCOUT", "home_hub": hubs[idx % len(hubs)]["id"]})
            spent += costs["SCOUT"]
            idx += 1
        else:
            break
    return out


def build_scenario(
    scen_id: str,
    name: str,
    biome: str,
    seed: int,
    *,
    budget: int = 950,
    max_fleet: int = 14,
    hub_specs: list[tuple[str, str, float, float, int]] | None = None,
    n_orders: int = 165,
    perish_prob: float = 0.35,
    heavy_prob: float = 0.25,
    crit_prob: float = 0.25,
    urgent_prob: float = 0.35,
    relay_prob: float = 0.15,
    max_wind: float = 14.0,
    n_storms: int = 2,
    n_surges: int = 1,
    n_nfzs: int = 1,
    blackout_plan: list[tuple[int, int, int]] | None = None,
    n_recon: int = 1,
    hidden_per_recon: int = 8,
    tight_deadline_mult: float = 1.0,
    late_recon: bool = False,
    heavy_bursts: bool = False,
    spoke_relay: bool = False,
    overlap_nfzs: bool = False,
) -> dict[str, Any]:
    rng = random.Random(seed)
    if hub_specs is None:
        hub_specs = [
            ("H1", "North Hub", 190.0, 240.0, 2),
            ("H2", "East Hub", 800.0, 290.0, 2),
            ("H3", "South Hub", 490.0, 780.0, 2),
        ]
    hubs = [
        {"id": hid, "name": hname, "x": float(hx), "y": float(hy), "charge_pads": int(pads)}
        for hid, hname, hx, hy, pads in hub_specs
    ]

    # Keep demand stable when changing the wind profile for the same seed.
    weather = random.Random(f"wind-{seed}")
    wind_schedule = []
    ang = weather.uniform(0, math.tau)
    for wt in range(0, 240, 45 if max_wind >= 20 else 60):
        ang += weather.uniform(math.pi / 2, 1.5 * math.pi)
        mag = weather.uniform(max_wind * 0.75, max_wind)
        wind_schedule.append({"tick": wt, "vx": round(math.cos(ang) * mag, 2), "vy": round(math.sin(ang) * mag, 2)})

    # Storms + surges
    storms: list[dict[str, Any]] = []
    for i in range(n_storms):
        sx = rng.uniform(280.0, 740.0)
        sy = rng.uniform(260.0, 740.0)
        vx = rng.uniform(-2.6, 2.6)
        vy = rng.uniform(-2.6, 2.6)
        if abs(vx) + abs(vy) < 1.2:
            vx = 2.0
        base_r = rng.uniform(62.0, 86.0)
        surges: list[dict[str, Any]] = []
        for j in range(n_surges):
            st = 50 + j * 70 + i * 15
            if st < 200:
                surges.append(
                    {
                        "warn_tick": max(0, st - 10),
                        "start_tick": st,
                        "end_tick": min(230, st + 48),
                        "surge_radius": round(base_r + rng.uniform(26.0, 44.0), 1),
                    }
                )
        storms.append(
            {
                "id": f"S{i+1}",
                "x": round(sx, 1),
                "y": round(sy, 1),
                "vx": round(vx, 2),
                "vy": round(vy, 2),
                "radius": round(base_r, 1),
                "surges": surges,
            }
        )

    # Dynamic NFZs (15-tick advance warning)
    nfzs: list[dict[str, Any]] = []
    for i in range(n_nfzs):
        if overlap_nfzs:
            # A staggered barrier across the east-west corridor. Adjacent
            # centers are at most 105 apart, less than two minimum radii.
            x = rng.uniform(485, 515)
            y = 500 + (i - (n_nfzs - 1) / 2) * 100
            st = 55 + i * 18
        else:
            x, y = rng.uniform(310, 690), rng.uniform(300, 700)
            st = 35 + i * 52
        if st > 200:
            break
        nfzs.append(
            {
                "id": f"NFZ-{i+1}",
                "x": round(x, 1),
                "y": round(y, 1),
                "radius": round(rng.uniform(68.0, 96.0), 1),
                "warn_tick": max(0, st - 15),
                "start_tick": st,
                "end_tick": min(235, st + 62),
            }
        )

    # Hub blackouts (15-tick advance warning)
    hub_blackouts: list[dict[str, Any]] = []
    if blackout_plan:
        for idx, (h_idx, st, dur) in enumerate(blackout_plan):
            hub_blackouts.append(
                {
                    "id": f"BO-{idx+1}",
                    "hub_id": hubs[h_idx]["id"],
                    "warn_tick": max(0, st - 15),
                    "start_tick": st,
                    "end_tick": min(238, st + dur),
                }
            )

    # Recon zones & hidden orders
    recon_zones: list[dict[str, Any]] = []
    hidden_orders: list[dict[str, Any]] = []
    for i in range(n_recon):
        active_t = rng.randint(105, 150) if late_recon else rng.randint(12, 35)
        rz_id = f"R{i+1}"
        # A parked Scout should not reveal the orders. Separate centers so
        # a single stationary sensor cannot unlock both zones.
        for _ in range(200):
            rz_x = round(rng.uniform(140, 860), 1)
            rz_y = round(rng.uniform(140, 860), 1)
            if (
                all(math.hypot(rz_x - h["x"], rz_y - h["y"]) > 185 for h in hubs)
                and all(math.hypot(rz_x - z["x"], rz_y - z["y"]) > 320 for z in recon_zones)
            ):
                break
        else:
            raise ValueError("Cannot place separated recon zones away from hubs")
        recon_zones.append(
            {
                "id": rz_id,
                "x": rz_x,
                "y": rz_y,
                "radius": round(rng.uniform(125, 140) if late_recon else rng.uniform(85, 105), 1),
                "active_tick": active_t,
                "expire_tick": min(225, active_t + 145),
            }
        )
        for j in range(hidden_per_recon):
            hub = rng.choice(hubs)
            prio = "CRITICAL" if j % 3 == 0 else ("URGENT" if j % 3 == 1 else "STANDARD")
            w = round(rng.uniform(1.4, 9.8), 1)
            ox = max(40.0, min(960.0, rz_x + rng.uniform(-160.0, 160.0)))
            oy = max(40.0, min(960.0, rz_y + rng.uniform(-160.0, 160.0)))
            rel_dl = max(18, int(round(rng.uniform(24, 46) * tight_deadline_mult)))
            perish = rng.random() < perish_prob
            hidden_orders.append(
                {
                    "id": f"HO{len(hidden_orders)+1:03d}",
                    "recon_zone_id": rz_id,
                    "x": round(ox, 1),
                    "y": round(oy, 1),
                    "hub_id": hub["id"],
                    "origin_hub_id": hub["id"],
                    "weight": w,
                    "priority": prio,
                    "rel_deadline": rel_dl,
                    "rel_expire": rel_dl + rng.randint(20, 35),
                    "base_reward": round(rng.uniform(115.0, 225.0), 1),
                    "perishable": perish,
                    "decay_rate": round(rng.uniform(0.018, 0.036), 4) if perish else 0.0,
                }
            )

    # Regular orders
    orders: list[dict[str, Any]] = []
    n_regular = n_orders - len(hidden_orders)
    if n_regular < 0:
        raise ValueError("Hidden orders exceed the requested order count")
    for i in range(n_regular):
        ox = round(rng.uniform(45.0, 955.0), 1)
        oy = round(rng.uniform(45.0, 955.0), 1)
        closest = min(hubs, key=lambda h: math.hypot(ox - h["x"], oy - h["y"]))
        relay = rng.random() < relay_prob and len(hubs) >= 2
        burst = heavy_bursts and i < 24
        transfer = relay and spoke_relay and not burst
        if transfer:
            # Hubs after the central transfer hub are spokes. Send light
            # consignments from one spoke past the center toward the opposite side.
            center = hubs[0]
            hub = rng.choice(hubs[1:])
            ox = round(2 * center["x"] - hub["x"] + rng.uniform(-75, 75), 1)
            oy = round(2 * center["y"] - hub["y"] + rng.uniform(-75, 75), 1)
        elif relay:
            far_hubs = [h for h in hubs if h["id"] != closest["id"]]
            hub = max(far_hubs, key=lambda h: math.hypot(ox - h["x"], oy - h["y"]))
        else:
            hub = closest

        r = rng.random()
        if r < crit_prob:
            prio = "CRITICAL"
        elif r < crit_prob + urgent_prob:
            prio = "URGENT"
        else:
            prio = "STANDARD"

        if transfer:
            weight = round(rng.uniform(1.5, 5.0), 1)
        elif rng.random() < heavy_prob:
            weight = round(rng.uniform(7.6, 13.8), 1)
        else:
            weight = round(rng.uniform(1.0, 7.4), 1)

        spawn = rng.randint(0, 195)
        if burst:
            # Three waves of eight Heavy-only requests, each at one depot.
            wave = i // 8
            hub = hubs[wave % len(hubs)]
            spawn = 25 + 65 * wave + rng.randint(0, 4)
            weight = round(rng.uniform(8.0, 14.0), 1)
            ox = round(hub["x"] + rng.uniform(-175, 175), 1)
            oy = round(hub["y"] + rng.uniform(-175, 175), 1)
        base_dl = rng.randint(42 if transfer else 28, 62)
        dl = min(238, spawn + max(16, round(base_dl * tight_deadline_mult)))
        exp = dl + rng.randint(20, 38)
        perish = rng.random() < perish_prob
        reward = round(rng.uniform(86.0, 205.0) + (18.0 if weight > 7.5 else 0.0), 1)

        orders.append(
            {
                "id": f"O{i+1:03d}",
                "x": min(1000, max(0, ox)),
                "y": min(1000, max(0, oy)),
                "hub_id": hub["id"],
                "origin_hub_id": hub["id"],
                "weight": weight,
                "priority": prio,
                "spawn_tick": spawn,
                "deadline_tick": dl,
                "expire_tick": exp,
                "base_reward": reward,
                "perishable": perish,
                "decay_rate": round(rng.uniform(0.018, 0.038), 4) if perish else 0.0,
            }
        )

    return {
        "id": scen_id,
        "name": name,
        "biome": biome,
        "description": f"Synthetic private-proxy scenario: {name}",
        "seed": seed,
        "max_ticks": 240,
        "fleet_budget": budget,
        "max_fleet_size": max_fleet,
        "default_fleet": _default_fleet(hubs, budget, max_fleet),
        "hubs": hubs,
        "storms": storms,
        "wind_schedule": wind_schedule,
        "no_fly_zones": nfzs,
        "hub_blackouts": hub_blackouts,
        "recon_zones": recon_zones,
        "orders": orders,
        "hidden_orders": hidden_orders,
    }


def make_synthetic_suite(base_seed: int = 1000) -> list[dict[str, Any]]:
    """Exercise the private-map hints without assuming any hidden layout."""
    return [
        build_scenario(
            "syn_01_tight_budget", "Tight Budget Valley", "valley", base_seed + 1,
            budget=680, n_orders=145, hidden_per_recon=6,
        ),
        build_scenario(
            "syn_02_heavy_cargo", "Heavy Cargo Freight", "mountain_frontier", base_seed + 2,
            budget=960, n_orders=155, heavy_bursts=True, heavy_prob=0.38, hidden_per_recon=6,
        ),
        build_scenario(
            "syn_03_pad_famine", "Pad Famine Urban", "urban_night", base_seed + 3,
            hub_specs=[("H1", "Core", 480, 480, 1), ("H2", "West", 170, 310, 1),
                       ("H3", "East", 820, 690, 2)],
            n_orders=170, n_nfzs=2, blackout_plan=[(2, 85, 45)], hidden_per_recon=6,
        ),
        build_scenario(
            "syn_04_rotating_blackouts", "Rotating Blackouts", "urban_night", base_seed + 4,
            n_orders=175, blackout_plan=[(0, 30, 48), (1, 75, 48), (2, 120, 48), (0, 165, 48)],
        ),
        build_scenario(
            "syn_05_super_gale", "Super Gale Archipelago", "archipelago", base_seed + 5,
            hub_specs=[("H1", "Atoll N", 220, 200, 2), ("H2", "Atoll E", 820, 240, 2),
                       ("H3", "Atoll W", 180, 780, 2), ("H4", "Atoll S", 810, 790, 2)],
            budget=1000, n_orders=170, max_wind=24, n_storms=3, n_surges=2,
            n_nfzs=2, overlap_nfzs=True, hidden_per_recon=6,
        ),
        build_scenario(
            "syn_06_hub_spoke_relay", "Hub-Spoke Relay Frontier", "mountain_frontier", base_seed + 6,
            hub_specs=[("H1", "Transfer", 500, 500, 3), ("H2", "West", 180, 500, 2),
                       ("H3", "North East", 660, 220, 2), ("H4", "South East", 660, 780, 2)],
            budget=940, relay_prob=0.55, spoke_relay=True, blackout_plan=[(0, 120, 35)],
            hidden_per_recon=10,
        ),
        build_scenario(
            "syn_07_cold_chain_blitz", "Cold Chain Blitz", "urban_night", base_seed + 7,
            budget=900, n_orders=185, perish_prob=0.68, crit_prob=0.40,
            tight_deadline_mult=0.82, n_nfzs=2, blackout_plan=[(0, 90, 40)], hidden_per_recon=6,
        ),
        build_scenario(
            "syn_08_hidden_recon_surge", "Late Hidden Recon Surge", "coastal_gale", base_seed + 8,
            hub_specs=[("H1", "West", 200, 500, 3), ("H2", "North", 620, 200, 2),
                       ("H3", "South", 660, 800, 2)],
            budget=980, n_orders=205, max_wind=18, n_recon=2, hidden_per_recon=12, late_recon=True,
        ),
        build_scenario(
            "syn_09_isolated_depots", "Isolated Depots", "archipelago", base_seed + 9,
            hub_specs=[("Pier", "Pier", 200, 245, 1), ("Quay", "Quay", 780, 270, 1),
                       ("Basin", "Basin", 480, 795, 1)],
            budget=690, n_orders=155, n_recon=0, max_wind=21, n_surges=2,
            heavy_bursts=True, relay_prob=0.08, blackout_plan=[(0, 25, 55), (1, 60, 46), (2, 145, 48)],
        ),
        build_scenario(
            "syn_10_relay_outages", "Relay Under Blackout", "mountain_frontier", base_seed + 10,
            hub_specs=[("Junction", "Junction", 500, 500, 1), ("Pass", "Pass", 175, 500, 1),
                       ("Ridge", "Ridge", 705, 215, 2), ("Vale", "Vale", 700, 790, 1)],
            budget=740, n_orders=182, max_wind=22, n_storms=3, n_surges=2,
            spoke_relay=True, relay_prob=0.50, heavy_bursts=True, perish_prob=0.55,
            blackout_plan=[(0, 40, 49), (1, 70, 45), (0, 150, 42), (2, 174, 35)],
            late_recon=True, hidden_per_recon=12,
        ),
    ]


def make_adversarial_suite(base_seed: int = 5000) -> list[dict[str, Any]]:
    """3 brutal worst-case edge maps stressing Min(private) (30% of Private Final!)."""
    return [
        build_scenario(
            "adv_01_min_budget_one_pad",
            "Minimal Budget 1-Pad Crunch",
            "urban_night",
            base_seed + 1,
            budget=680,
            hub_specs=[("H1", "West Pad", 220, 500, 1), ("H2", "East Pad", 780, 500, 1)],
            n_orders=160,
            heavy_prob=0.35,
            n_storms=2,
            n_surges=2,
            n_nfzs=2,
            blackout_plan=[(0, 80, 35)],
            n_recon=1,
            hidden_per_recon=8,
        ),
        build_scenario(
            "adv_02_nfz_corridor_wall",
            "NFZ Corridor Wall + Surge",
            "coastal_gale",
            base_seed + 2,
            budget=840,
            hub_specs=[("H1", "West", 160, 500, 2), ("H2", "East", 840, 500, 2)],
            n_orders=175,
            max_wind=22.0,
            n_storms=2,
            n_surges=2,
            n_nfzs=3,
            overlap_nfzs=True,
            relay_prob=0.45,
            n_recon=2,
            hidden_per_recon=6,
        ),
        build_scenario(
            "adv_03_all_hubs_blackout_wave",
            "Sequential Blackout Wave",
            "archipelago",
            base_seed + 3,
            budget=820,
            hub_specs=[("H1", "Alpha", 200, 220, 2), ("H2", "Beta", 800, 240, 2), ("H3", "Gamma", 500, 780, 1)],
            n_orders=205,
            heavy_bursts=True,
            perish_prob=0.55,
            tight_deadline_mult=0.78,
            max_wind=20.0,
            n_storms=2,
            n_surges=2,
            n_nfzs=2,
            blackout_plan=[(0, 40, 45), (1, 88, 45), (2, 136, 45), (0, 180, 40)],
            n_recon=2,
            hidden_per_recon=8,
        ),
    ]


def validate(sc, *, proxy=True):
    """Validate a complete input before launching a controller or writing files."""
    def require(ok, what):
        if not ok:
            raise ValueError(f"{sc.get('id')}: invalid {what}")

    def number(value):
        return type(value) in (int, float) and math.isfinite(value)

    def ticks(obj, *names):
        times = [obj[k] for k in names]
        require(all(type(t) is int and t >= 0 for t in times)
                and all(x < y for x, y in zip(times, times[1:])), str(names))
        return times

    def ids(items):
        keys = {item["id"] for item in items}
        require(len(keys) == len(items) and all(isinstance(k, str) and k for k in keys), "IDs")
        return keys

    ids([sc])
    limit = sc["max_ticks"]
    require(limit == 240 and type(sc["seed"]) is int and 1 <= sc["max_fleet_size"] <= 14, "config")
    budget = sc["fleet_budget"]
    require(type(budget) is int and budget > 0 and (not proxy or 680 <= budget <= 1000), "budget")
    hubs = ids(sc["hubs"])
    require(len(hubs) >= 2 and all(type(h["charge_pads"]) is int and h["charge_pads"] > 0
                                  for h in sc["hubs"]), "hubs/pads")
    _, errors = validate_fleet_draft(sc["default_fleet"], budget, sc["max_fleet_size"], hubs)
    require(not errors, str(errors))
    orders = sc["orders"] + sc["hidden_orders"]
    ids(orders)
    require(145 <= len(orders) <= 205, "order count")
    zones = ids(sc["recon_zones"])
    for item in orders + sc["hubs"] + sc["storms"] + sc["no_fly_zones"] + sc["recon_zones"]:
        require(all(number(item[k]) and 0 <= item[k] <= 1000 for k in ("x", "y")), item["id"])
    for order in orders:
        require(order["hub_id"] in hubs and order["origin_hub_id"] in hubs, "origin")
        require(order["priority"] in PRIORITY_WEIGHTS and number(order["base_reward"])
                and order["base_reward"] > 0 and number(order["weight"])
                and 0 < order["weight"] <= DRONE_SPECS["HEAVY"]["max_payload"], "payload/reward")
        rate = order["decay_rate"]
        require(type(order["perishable"]) is bool and number(rate) and
                (0 < rate <= 1 if order["perishable"] else rate == 0), "decay")
    for order in sc["orders"]:
        require(ticks(order, "spawn_tick", "deadline_tick", "expire_tick")[0] < limit, "spawn")
    for order in sc["hidden_orders"]:
        require(order["recon_zone_id"] in zones and ticks(order, "rel_deadline", "rel_expire")[0] > 0,
                "hidden order")
    for zone in sc["recon_zones"]:
        require(ticks(zone, "active_tick", "expire_tick")[-1] < limit, "recon")
    for group in ("storms", "no_fly_zones", "hub_blackouts"):
        ids(sc[group])
    for obj in sc["storms"] + sc["no_fly_zones"] + sc["recon_zones"]:
        require(number(obj["radius"]) and obj["radius"] > 0, "radius")
    for obj in sc["wind_schedule"] + sc["storms"]:
        require(all(number(obj[k]) for k in ("vx", "vy")), "velocity")
    wind = [ticks(w, "tick")[0] for w in sc["wind_schedule"]]
    require(wind and wind[0] == 0 and wind == sorted(set(wind)) and wind[-1] < limit, "wind")
    surges = []
    for storm in sc["storms"]:
        for surge in storm["surges"]:
            require(number(surge["surge_radius"]) and surge["surge_radius"] > storm["radius"], "surge")
            surges.append(surge)
    for event in surges + sc["no_fly_zones"] + sc["hub_blackouts"]:
        require(ticks(event, "warn_tick", "start_tick", "end_tick")[-1] < limit, "hazard")
    require(all(b["hub_id"] in hubs for b in sc["hub_blackouts"]), "blackout")
    engine = SimulationEngine(sc, record_replay=False)
    require(engine.get_score(as_of_tick=limit-1)["stats"]["spawned_orders"] == len(orders), "denominator")
    return dict(id=sc["id"], seed=sc["seed"], budget=budget, hubs=len(hubs),
                pads=sum(h["charge_pads"] for h in sc["hubs"]), orders=len(orders),
                heavy=sum(o["weight"] > 7.5 for o in orders),
                perishable=sum(o["perishable"] for o in orders),
                critical=sum(o["priority"] == "CRITICAL" for o in orders),
                hidden=len(sc["hidden_orders"]), storms=len(sc["storms"]), surges=len(surges),
                nfz=len(sc["no_fly_zones"]), blackouts=len(sc["hub_blackouts"]), recon=len(zones),
                validation="PASS")


def generate(directory, seed, validate_only=False):
    pending = {}
    manifest = []
    for suite, scenarios in (("synthetic", make_synthetic_suite(seed)),
                             ("adversarial", make_adversarial_suite(seed + 4000))):
        for sc in scenarios:
            path = directory / suite / (sc["id"] + ".json")
            if path in pending or path.is_symlink() or path.parent.is_symlink():
                raise ValueError(f"Duplicate or redirected map: {path}")
            if validate_only:
                existing = json.loads(path.read_bytes())
                validate(existing)
                if existing != sc:
                    raise ValueError(f"{path.name} differs from the expected archetype for seed {seed}")
            manifest.append(validate(sc))
            pending[path] = json.dumps(sc, indent=2) + "\n"
    if not validate_only:
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            for path, data in pending.items():
                staged = Path(tmp) / path.name
                staged.write_text(data, encoding="utf-8")
                path.parent.mkdir(exist_ok=True)
            for path in pending:
                (Path(tmp) / path.name).replace(path)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate or check both local scenario suites.")
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "synthetic_scenarios")
    parser.add_argument("--validate-only", action="store_true", help="Compare existing maps with the seeded generator")
    args = parser.parse_args()
    try:
        manifest = generate(args.output_dir, args.seed, args.validate_only)
    except (OSError, KeyError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
