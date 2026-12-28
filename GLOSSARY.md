# GLOSSARY.md — Decode the Storm Domain Terms

- **Draft Order (`select_fleet` order):** Exact tick execution order (`D01_*`, `D02_*`, ...). Placing `HEAVY` before `RUNNER`/`SCOUT` allows same-tick `UNLOAD` → `LOAD` hub relays with 0 wasted ticks.
- **Origin Hub (`origin_hub_id`):** Immutable spawning hub of an order. `energy_efficiency` `useful_work` always measures distance from `origin_hub_id` to `(order.x, order.y)` even after relays.
- **First Loaded Tick (`first_loaded_tick`):** Immutable tick when a perishable order was first loaded. Freshness decay (`max(0.35, 1 - decay_rate * transit)`) never resets on `UNLOAD`.
- **Grace Window:** `deadline_tick < delivered_tick <= expire_tick`. Pays `50%` of fresh `delivery_value`, `0` `ontime_sla`, `0` `early_bonus`.
- **Early Bonus:** Uncapped up to `+60.0` extra pts above `1000` for on-time `CRITICAL`/`URGENT` deliveries proportional to remaining `(deadline - delivered) / (deadline - spawn)`.
- **Hub Blackout:** `WARNING` (`15`-tick countdown) → `OUTAGE` (`0.0` charge rate, `NO_POWER`, not an invalid action).
- **Storm Surge:** `10`-tick `WARNING` → `SURGE` (radius ramps up over 5 ticks, holds, ramps down 5 ticks). Storm moves by `(vx + 0.15*wind.vx, vy + 0.15*wind.vy)`.
- **Recon Zone:** Triggered when any drone's flight segment intersects a circle of radius `drone.sensor_radius` (`SCOUT = 160`) around `(rz.x, rz.y)` — `rz.radius` is visual only. Hidden orders count in `total_possible_weighted` even if never scanned!
- **Safety Margin (Zero-Crash Invariant):** Drone only commits to a leg when `battery >= leg_drain + worst_case_rtb_drain_to_powered_hub + safety_buffer`.
- **Anti-Kamikaze Rule:** Airborne `DELIVER` costs `0.3 * storm_mult + nfz_extra`. If `battery + 1e-6 < drain`, drone crashes and delivery fails.
