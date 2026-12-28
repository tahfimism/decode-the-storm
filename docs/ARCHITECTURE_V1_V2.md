# ARCHITECTURE_V1_V2.md — Whiteboard Design & Exact Physics Spec (`M1` → `M3`)

> Single 1-page reference for `M3` (`submissions/team_bot.py`) **and** the `35% Strategy & Trade-offs` section of the 3–5 min English video.

---

## 1. Decision Pipeline (Every Tick, `0..239`)

```text
select_fleet(config)              [once, stateless, draft order = tick execution order!]
        │
        ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │ 1. Forecast & Hazard Map  (wind t..t+20, storm drift+surge, NFZ, BO)│
  │ 2. State Classification   (docked / airborne / carrying / low-bat)  │
  │ 3. Recon Planner          (assign SCOUT to unscanned recon_zones)   │
  │ 4. Charge & Blackout Mgr  (pre-charge before OUTAGE, pad-load bal.) │
  │ 5. Order Scoring & Batch  (val/tick × freshness × slack + sector)   │
  │ 6. Relay Opportunity      (HEAVY -> forward hub -> RUNNER/SCOUT)    │
  │ 7. Steering & Detour      (wind-comp + circle-tangent NFZ/storm)    │
  │ 8. ZERO-CRASH Shield      (exact drain + RTB to powered hub + buf)  │
  └─────────────────────────────────────────────────────────────────────┘
        │
        ▼
  plain list[dict] (<=1 action/drone, deterministic, debug_label <= 32 chars)
```

---

## 2. Exact Math `M3` Must Use (Zero Approximations!)

### A. `select_fleet(config)` — Draft Order = Relay Order
- **Tick execution order** follows draft index (`D01, D02, ...`). **Always list `HEAVY` first → `RUNNER` second → `SCOUT` last** so a `HEAVY` can `UNLOAD` at a forward hub and a `RUNNER`/`SCOUT` can `LOAD` + launch **on the same tick (0-tick relay)**.
- Distribute drones across hubs weighted by **`charge_pads`** (avoid piling drones on 1-pad hubs!).
- Adaptive mix rules (no hardcoded hub IDs or coordinates):
  - **Recon present (`initial_recon_zones` non-empty):** guarantee `>= 1` `SCOUT` (`sensor_radius = 160`, placed near the closest hub to the earliest recon zone).
  - **High wind (`max_wind >= 15`) or `coastal_gale` / `archipelago`:** bias toward `RUNNER` + `HEAVY` (larger batteries survive `2.4x` storm gusts better than `SCOUT = 85`).
  - **High density / `urban_night`:** favor `RUNNER` (speed `32`, payload `7.5`, balanced battery `115`).
  - **Tight budget (`< 800`):** maximize drone count *without* starving heavy payload capability (`>= 1` `HEAVY` if affordable, fill with `RUNNER`/`SCOUT` to use remaining budget cleanly).

### B. Exact One-Step Wind-Compensated Steering (`MOVE`)
- Engine executes:
  `step = min(dist, eff_speed)` where `eff_speed = max_speed * (0.55 if in_storm_start) * (0.50 if in_active_nfz_start)`
  `new_pos = clamp(pos + dir * step + 0.35 * wind, 0, 1000)`
- **Wind compensation:** Aim toward `desired_delta = (target - pos) - 0.35 * wind`, normalized to `eff_speed` (fallback to straight target vector if `hypot < 1e-6`). When distance to target is `<= eff_speed`, setting target = `pos + (target - pos) - 0.35 * wind` (clamped `[0, 1000]`) lands **directly on top** of the hub/drop point in 1 tick!

### C. Exact Drain & Zero-Crash Shield (Instant `+125` pts!)
- `MOVE` drain:
  `(base_drain + 0.035 * actual_dist + 0.12 * payload_weight) * (2.4 if intersects_storm) + (6.0 if intersects_active_nfz)`
- Airborne `DELIVER` drain (anti-kamikaze!): `0.3 * (2.4 if in_storm) + (6.0 if in_nfz)` — **must satisfy `battery >= drain + 0.05`** (crash if not!).
- **Commit invariant:** Only fly a leg if:
  `battery >= exact_step_drain + est_rtb_drain(next_pos, best_powered_hub, remaining_weight) + safety_margin`
  where `best_powered_hub` ignores any hub currently in `OUTAGE` **or** entering `OUTAGE` before ETA (with `+1` tick buffer!).
- **Fallback if invariant fails:** Immediately steer toward the **lowest-drain reachable powered hub** (using tangent detour if storm/NFZ blocks). If airborne at `<= 20` of order and safe `DELIVER` leaves enough RTB, deliver first; else drop at hub or RTB empty.

### D. Circle-Tangent Avoidance (NFZ First, Storm Cost-Aware)
- **Active (or `WARNING` activating within ETA) NFZ:** Always route around using the **2 circle-tangent waypoints** at radius `r + 8.0` (never cross an active NFZ: costs `+6.0` drain + `0.50x` speed + `-5%` safety = `-6.25` pts!). Pick the tangent that keeps the drone inside `[0, 1000]` and minimizes total `dist(pos, wp) + dist(wp, target)`.
- **Storm (with 10-tick surge forecast):** Predict storm center `(x + t*(vx + 0.15*wvx), y + t*(vy + 0.15*wvy))` with bounce reflection. Detour via tangent `r_eff + 8.0` whenever `detour_dist < 2.1 * direct_dist` (storm costs `2.4x` drain AND `0.55x` speed → detouring beats flying through almost every time!).

### E. Priority / Freshness / Early-Bonus Order Scoring
- Order weighted value: `pw = {"CRITICAL": 4.0, "URGENT": 2.0, "STANDARD": 1.0}[prio]`, `val = base_reward * pw`.
- Estimate `eta_ticks` and `delivery_tick = tick + eta_ticks`:
  - If `delivery_tick > expire_tick`: **skip (impossible!).**
  - Freshness factor (if `perishable`): `max(0.35, 1.0 - decay_rate * (delivery_tick - first_loaded))`.
  - SLA multiplier: `1.56` if `delivery_tick <= deadline_tick` (`450 + 250 = 700` vs `450`), plus `+0.13 * slack_frac` for `CRITICAL`/`URGENT` early bonus; `0.50` in grace window (`delivery_tick > deadline_tick`).
  - Score per tick: `expected_pts / max(1.0, total_trip_ticks)` (preferring local orders at current hub to avoid empty repositioning flights!).
- **Multi-order batching (`v2`):** Seed with the top-scoring local order, greedily add up to `2–3` extra local orders that (a) fit `max_payload`, (b) stay inside `battery` for the full closed tour + return + margin, (c) improve `total_value / total_tour_ticks`, and (d) don't push the seed order past `deadline_tick`. Order stops by deadline / nearest-neighbor (2-opt optional for `<=4` stops).

### F. Blackout, Pad-Aware Charging & Recon
- **Charging target:** Charge to `min(max_battery, max(75% * max_battery, needed_for_best_order + margin))` when idle at hub; break off early at `>= 65%` if a `CRITICAL` order is about to miss deadline.
- **Blackout avoidance:** If docked hub has `power_status == "WARNING"` and `blackout_in <= 12`, top up **now** (before outage) or dispatch charged drones out! Low-battery drones pick the powered hub minimizing `travel_drain + 8.0 * (queue_count / max(1, charge_pads))`.
- **Recon sweep (`v2`):** For any active unscanned `recon_zone` (remember trigger uses **`drone.sensor_radius`**, NOT `rz.radius`!), send the nearest idle/available `SCOUT` (fallback `RUNNER`) toward the edge point `rz.center - unit * (sensor_radius - 12.0)` — saves up to **`148` units** of flight each way!

---

## 3. Cut-Line Rules (`20:00` & `21:15`, Enforced by `M1`)

| Time | Keep ONLY If... | Otherwise... |
|---|---|---|
| **`19:15`** | `v1` achieves `crashes == 0`, `nfz == 0`, `invalid == 0` across **all 15 maps** | Stop adding features until safety shield is 100% airtight! |
| **`20:00`** | Multi-order batching or recon sweep lifts **`Synthetic Final` (`0.7A + 0.3M`)** by `>= +15` pts | Keep the simpler version and focus on worst-map (`Min`) fixes |
| **`20:45`** | Hub-to-hub relay lifts **`syn_06` / `pub_04`** *without* dropping any other map's `Min` | Cut relay complexity — cleaner controller wins both `Min` and Video! |
| **`22:00`** | **HARD CODE FREEZE** | Only P0 crash/AST fixes after `22:00`; protect the 40m video window! |

---

## 4. Exact `v1` Acceptance Bar

- `run.py --bot submissions/team_bot.py --check --all` → **PASS** (deterministic, `init_cpu < 1000 ms`, `total_cpu < 5000 ms`, `max_wall < 200 ms`).
- `Public Final` (`0.7A + 0.3M`): jump from **`151.51`** → **`>= 420.0`** (`crashes = 0`, `nfz = 0`, `invalid = 0`).
- `Synthetic Final` (`0.7A + 0.3M`): jump from **`116.97`** → **`>= 350.0`** (`crashes = 0`, `nfz = 0`, `invalid = 0`).
- `Adversarial Final` (`0.7A + 0.3M`): jump from **`72.65`** → **`>= 250.0`** (`crashes = 0`, `nfz = 0`, `invalid = 0`).
