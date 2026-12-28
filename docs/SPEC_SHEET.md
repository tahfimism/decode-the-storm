# SPEC_SHEET.md — Decode the Storm (`skyfleet` Engine `2.1.0`)

> **Verified directly against** `README.md`, `skyfleet/{engine,helpers,scoring,security,validator}.py`, and all 4 `scenarios/*.json`.

## 1. Environment, Limits & Sandbox
- **Language:** Single Python file (`DD-2026-E1056459.py`), Python `3.9+` (local: `3.12.3`). **No C++ / no multi-file imports.**
- **Allowed imports:** `__future__`, `math`, `heapq`, `collections`, `itertools`, `statistics`, `random`, `dataclasses`, `typing`, `functools`, `bisect`, `copy`, `enum`, `json`, `numpy` (safe subset — no I/O/`ctypeslib`/`f2py`/`distutils`/`testing`/`npyio`), `skyfleet.helpers` (`from ...` or `import ... as <alias>`).
- **Blocked:** `os`, `sys`, `subprocess`, `socket`, `requests`, `pathlib`, `io`, `builtins`, `open`, `eval`, `exec`, `compile`, `dir`, `vars`, `globals`, `locals`, `memoryview`, `help`, `exit`, `quit`, `setattr`, `delattr`, `SystemExit`, `KeyboardInterrupt`, `BaseException`, dynamic/aliased `getattr`, dunders/frames (`__dict__`, `__class__`, `f_globals`, etc.).
- **Runtime limits:**
  - `load + select_fleet + __init__`: **`<= 5,000 ms`** CPU
  - Total `decide()` (240 ticks): **`<= 30,000 ms`** CPU (`125 ms/tick` avg)
  - Single-tick wall-clock: **`<= 2,000 ms`**
- **Determinism:** Engine runs controller twice and compares exact score, every frame, and events (`run.py --check --all`).
- **AI rules:** AI & coding agents allowed. **Video MUST use own voice or clear written captions — NO AI-generated voiceovers.**

## 2. Exact Simulation Contract (`SkyFleetController`)
- **Map:** `1000.0 x 1000.0`, `max_ticks = 240`, `hub_dock_radius = 25.0`, `delivery_radius = 20.0`, `charge_rate = 9.0/tick`.
- **Optional `select_fleet(self, config) -> list[dict] | None`:** Stateless pre-init draft. Plain `list` of `1..14` dicts `{"drone_class": "SCOUT"|"RUNNER"|"HEAVY", "home_hub": hub_id}`, total cost `<= fleet_budget`. **Draft order = tick execution order (`D01_*, D02_*, ...`).**
- **`__init__(self, config)`:** Receives finalized `config["drones"]`, `hubs`, `initial_storms`, `initial_wind_forecast` (`tick <= 20`), `initial_hub_blackouts` (`warn_tick <= 20`), `initial_recon_zones` (all zones visible from tick 0!).
- **`decide(self, state) -> list[dict]`:** Plain `list` of at most 1 action per drone (`MOVE`, `LOAD`, `UNLOAD`, `DELIVER`, `CHARGE`, `IDLE`; optional `debug_label <= 32 chars`).
- **Drone specs:**
  | Class | Cost | Max Speed | Max Payload | Max Battery | Base Drain | Sensor Radius |
  |---|---:|---:|---:|---:|---:|---:|
  | `SCOUT` | `80` | `42.0` | `4.0 kg` | `85.0` | `0.9` | `160.0` |
  | `RUNNER` | `110` | `32.0` | `7.5 kg` | `115.0` | `1.1` | `100.0` |
  | `HEAVY` | `150` | `22.0` | `16.0 kg` | `155.0` | `1.5` | `80.0` |

## 3. Exact Physics & Hazard Mechanics
- **Movement (`MOVE`):** `eff_speed = max_speed * (0.55 if in_storm_start) * (0.50 if in_active_nfz_start)`; `step = min(dist, eff_speed)`; `nx = clamp(x + (dx/dist)*step + 0.35*wind.vx, 0, 1000)` (same for `y`).
- **MOVE drain:** `(base_drain + 0.035*actual_dist + 0.12*payload_weight) * (2.4 if intersects_storm) + (6.0 if intersects_active_nfz)`.
- **IDLE / DELIVER drain:** At hub (`<=25`): `0.0`. Airborne `IDLE`: `0.6 * storm_mult + nfz_extra`. Airborne `DELIVER`: `0.3 * storm_mult + nfz_extra` (**anti-kamikaze:** if `battery + 1e-6 < drain`, drone crashes and delivery fails!). `LOAD`/`UNLOAD`/`CHARGE`: `0.0`.
- **Crash rule:** Crashes permanently if `battery + 1e-6 < drain`, or `battery <= 0.0 and not at_hub`. Carried orders become `FAILED`.
- **Charging:** `OUTAGE` hubs give `+0.0` (`NO_POWER`, not an invalid action). Online hubs sort requesters by `(battery/max_battery, id)` ascending; first `charge_pads` drones get `+9.0`, rest `WAITING_PAD` (`0.0`).
- **Storms:** Drift each tick by `(vx + 0.15*wind.vx, vy + 0.15*wind.vy)`, bounce off `[0, 1000]`. Surges give 10-tick warning (`ramp 5 ticks up / 5 ticks down`).
- **NFZs & Blackouts:** 15-tick advance warning (`WARNING` → `ACTIVE`/`OUTAGE`). Crossing active NFZ adds `+1 nfz_violations` (max 1/drone/tick) and `+6.0` drain.
- **Recon zones:** Trigger when segment intersects circle centered at `(rz.x, rz.y)` with **`drone.sensor_radius`** (NOT `rz.radius`!). Hidden orders spawn immediately at `origin_hub_id` and **always count in scoring denominator**.
- **Perishables:** `freshness = max(0.35, min(1.0, 1.0 - decay_rate * (delivered_tick - first_loaded_tick)))`. Clock starts at `first_loaded_tick` and persists across `UNLOAD` relays!
- **Same-tick relays:** Execute in fleet draft order! `D01` `UNLOAD` → `D02` `LOAD` works in 0 ticks.

## 4. Exact Scoring & Composite Formulas
- **Priority weights:** `STANDARD = 1.0`, `URGENT = 2.0`, `CRITICAL = 4.0`. Order value `val = base_reward * priority_weight`.
- **Scenario score (`1000` base + up to `+60` uncapped `early_bonus`):**
  - `delivery_value` (`450`): `450 * clamp01(delivered_weighted / total_possible_weighted)` (on-time `1.0 * fresh_val`; grace window `0.5 * fresh_val`).
  - `ontime_sla` (`250`): `250 * clamp01(ontime_weighted / total_possible_weighted)`.
  - `energy_efficiency` (`175`): `useful_work = sum((weight + 2.0) * dist(origin_hub, order))`; `eff_raw = useful_work / total_battery_used`; `coverage = clamp01(delivered / max(1, 0.30 * total_orders))`; `175 * (eff_raw / (eff_raw + 32.0)) * coverage`.
  - `fleet_safety` (`125`): `0` if 0 deliveries else `125 * clamp01(1 - 0.20*crashes - 0.05*nfz_viol - 0.004*invalid)`.
  - `early_bonus` (`+60` uncapped): `60 * clamp01(early_weighted / total_possible_weighted)` for on-time `CRITICAL`/`URGENT` (`slack_frac = (deadline - delivered) / max(1, deadline - spawn)`).
- **Aggregation:** `Final = 0.70 * Avg + 0.30 * Min` (**worst map counts 30%!**).
- **Composite:** `0.60 * Private Final (7 maps) + 0.10 * Public Final (4 maps) + 0.30 * (video_score_100 * 10.0)`.
- **Tie-breakers:** composite → private_final → min private → crashes (asc) → NFZ viol (asc) → invalid (asc) → avg CPU (asc) → team code.

## 5. Public Baseline Benchmark (`bot.py`)
| Scenario | Biome | Budget | Orders (`perish` / `hidden`) | Hubs (pads) | Starter Score | Crashes |
|---|---|---:|---|---|---:|---:|
| `pub_01_valley_ops` | `valley` | `1000` | `145` (`36` / `0`) | 3 (`3/3/3`) | `200.95` | `9` |
| `pub_02_gale_corridor` | `coastal_gale` | `1050` | `155` (`58` / `6`) | 4 (`3/3/2/2`) | `176.90` | `8` |
| `pub_03_cold_chain_surge` | `urban_night` | `1000` | `160` (`79` / `6`) | 3 (`2/2/1`) | `215.88` | `9` |
| `pub_04_frontier_relay` | `mountain_frontier` | `1100` | `145` (`31` / `8`) | 3 (`3/2/2`) | `100.22` | `10` |
- **Starter Public Final:** `0.70 * 173.49 + 0.30 * 100.22 =` **`151.51`** (massive room — `fleet_safety = 0.0` on all 4 maps!).

## 6. Clues About the 7 Private Hidden Maps (`60%`)
- `145–205` orders (heavily over-subscribed), tighter `fleet_budget` (e.g., `700–1000`), heavier cargo, pad shortages (`1`-pad hubs), rotating/overlapping hub blackouts, hub-and-spoke relays, multiple surging storms + stronger winds, larger/later recon zones.

## 7. Chosen Winning Architecture (Whiteboard-Ready)
1. **Adaptive Fleet Draft (`select_fleet`):** Infer archetype from `biome` + hub count/pads + budget + initial recon/blackouts/wind. Mix `HEAVY` (placed first for **0-tick relay**!), `RUNNER` (workhorse), and `SCOUT` (recon + fast urgent/perishable). Distribute across hubs proportional to pad capacity (avoiding low-pad bottlenecks).
2. **Exact Physics Predictor & Safety Shield:** Compute exact wind-compensated steering vector toward target (accounting for `0.35 * wind`, storm/NFZ speed mults, and storm bounce/surge forecast). Before issuing any `MOVE` or airborne `DELIVER`, verify battery covers **exact step drain + safe return drain to nearest powered hub + safety margin**! If not, abort/RTB immediately → target **`0` crashes, `0` NFZ violations, `0` invalid actions**.
3. **2-Step Tangent Hazard Avoidance:** Route around active/imminent NFZs (and storms when detour < `2.4x` cost) using exact circle-tangent waypoints (`segment_intersects_circle`).
4. **Priority-Aware Multi-Order Batching & Value/Tick Assignment:** Greedy cluster/beam batching respecting `max_payload`, perishable `decay_rate`, `CRITICAL=4/URGENT=2/STANDARD=1`, early-bonus slack, and **hub-to-hub route insertion** (relay `UNLOAD` when dropping a bundle at a closer forward hub lets a `SCOUT`/`RUNNER` finish faster!).
5. **Proactive Blackout & Pad-Aware Charging:** Pre-charge before hub `WARNING` blackouts, divert low-battery drones to powered hubs with fewest queued chargers (`occupied_pads` + planned charges), never wait at `OUTAGE` hubs.
6. **Opportunistic & Dedicated Recon Sweep:** Assign a fast `SCOUT` (`sensor_radius=160`) to graze active `recon_zones` early so hidden orders join the pool before mid-game.
