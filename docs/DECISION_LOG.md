# DECISION_LOG.md — Decode the Storm Experiment Log (Feeds 30% Video)

> Record **every** iteration including reverted ones! Video rubric rewards Strategy & Trade-offs (`35%`) + Replay Walkthrough (`30%`) + Generalization (`20%`) + Honest Limitations (`15%`).

## 1. Version Scoreboard (`Final = 0.70 × Avg + 0.30 × Min`)

| # | Time | Version | Change & Plain-English Reason | `Public Final` (4 maps) | `Synthetic Final` (8 maps) | `Adversarial Final` (3 maps) | `Unseen Sweep` (`n=5`) | Crashes / NFZ / Inv (`pub`+`syn`+`adv`) | Max CPU / Wall | Keep? | Key Lesson / Failure Mode |
|---|---|---|---|---:|---:|---:|---:|---|---:|---|---|
| 0 | `18:37` | `v0` (`bot.py` starter, PR #5/#6 `M2` suite) | Naive greedy 1-order, fixed `<40` charge, ignores storms/NFZs/wind/blackouts/recon/relays | **`151.51`** (`avg 173.49`, `min 100.22`) | **`92.64`** (`avg 109.20`, `min 54.00`, `n=10`) | **`56.75`** (`avg 65.50`, `min 36.34`) | **`87.14`** (`avg 92.12`, `min 75.52`, `n=5`) | `131 / 92 / 0` | `4.5 ms` / `0.065 ms` | Base | `fleet_safety = 0.0` on every map! `131` crashes & `92` NFZ hits throw away huge points immediately |
| 1 | `18:55` | `v1` (`feat/m3-solver` `c0e34b0`, `9099a35`) | Exact wind/hazard/battery landing sim before dispatch, batching, hub demand balance, blocked return recovery | **`631.74`** (`avg 649.36`, `min 590.62`) | **`562.75`** (`avg 596.46`, `min 484.09`, `n=10`) | **`528.48`** (`avg 537.40`, `min 507.68`) | **`562.70`** (`avg 581.50`, `min 518.83`, `n=10`) | **`0 / 0 / 0`** | `655.3 ms` / `10.979 ms` | **Yes** | **`+480` public, `+470` syn, `+472` adv!** `100%` recon scanned (`14/14`), `fleet_safety = 125.0` on `27/27` maps, zero overfit (`562.75` vs `562.70`!). Next bottleneck: `syn_10_relay_outages` (`484.09`) & `val`/`sla` (`223–288`/`450`) |
| 2 | `<TIME>` | `v2` | Multi-order batching + `SCOUT` edge-graze recon sweep + `HEAVY→RUNNER/SCOUT` 0-tick relay | `<FILL>` | `<FILL>` | `<FILL>` | `<FILL>` | `<FILL>` | `<FILL>` | Yes/No | `<FILL>` |
| 3 | `<TIME>` | `v3` | Worst-map (`Min`) hardening & ablation tuning (cut brittle rules) | `<FILL>` | `<FILL>` | `<FILL>` | `<FILL>` | `<FILL>` | `<FILL>` | Yes/No | `<FILL>` |

## 2. Public Baseline Per-Map Reference (`v0` = `bot.py`)
- `pub_01_valley_ops`: `200.95` (`deliv 28/145`, `crashes 9`, `safe 0.0`)
- `pub_02_gale_corridor`: `176.90` (`deliv 26/155`, `recon 1/1`, `crashes 8`, `safe 0.0`)
- `pub_03_cold_chain_surge`: `215.88` (`deliv 38/160`, `recon 1/1`, `crashes 9`, `safe 0.0`)
- `pub_04_frontier_relay`: `100.22` (`deliv 15/145`, `recon 1/1`, `crashes 10`, `safe 0.0`) ← **worst public map (`Min` = 30%!)**

## 3. Rejected / Reverted Ideas (Proves Judgment & Anti-Overfit!)
- `<LOG EVERY REJECTED EXPERIMENT: what you tried, why it looked promising, why synthetic Min rejected it>`

## 4. AI Workflow Disclosure (Final 30s of Video)
- **What AI accelerated:** Fork harness setup (`tools/{bench,stress_gen,sweep,visualize,pack}.py`), AST/physics reference extraction, debugging tangent/wind math, chart generation.
- **What the team designed, verified & can explain:** `<fill as v1/v2 land — e.g., zero-crash invariant, draft-order 0-tick relay insight, batching trade-offs, worst-map ablations>`
