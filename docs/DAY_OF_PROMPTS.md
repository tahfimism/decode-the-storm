# DAY_OF_PROMPTS.md — Live Sub-Task Prompts (`Decode the Storm`, 5h Finale)

> **Event Clock:** `18:00 – 23:00` (`Code Freeze: 22:00`). **Zero placeholders.** Copy your exact role prompt below into Claude Code / Antigravity / Codex / ChatGPT.

---

## `M1` — Captain (Architecture, Decisions, Issues & English Video Script)
```text
You are M1 (Captain). Read AGENTS.md, docs/SPEC_SHEET.md, GLOSSARY.md, and docs/VIDEO_STORYBOARD.md.
Commit prefix: `[Gemini]` or `[Claude]`. Branch: `feat/m1-docs`.

Owned files ONLY: `docs/**`, `GLOSSARY.md`, `HACKATHON_MASTER_PLAN.md`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `.agents/skills/**`, `.claude/skills/**`, `.github/**`.
DO NOT TOUCH: `skyfleet/**, scenarios/**, run.py, bot.py, viewer/**`, `submissions/**`, `tools/**`, `scenarios/**`.

Tasks:
1. Keep `docs/DECISION_LOG.md` updated after every `bench.py` milestone (`v0 -> v1 -> v2 -> final`) with exact Public Final, Private-Proxy Final (`0.70*Avg + 0.30*Min`), crashes, NFZ viols, invalid actions, and rejected ideas.
2. Track the 20:00 cut-line: cut any complex heuristic that doesn't lift Private-Proxy `0.70*Avg + 0.30*Min`.
3. At 21:30, finalize the 3–5 min English script inside `docs/VIDEO_STORYBOARD.md` hitting all 4 rubric criteria (Strategy 35%, Replay 30%, Generalization 20%, Honest Limitations & AI workflow 15% — NO AI voiceover!).
```

---

## `M2` — Co-Lead (Private-Proxy Generator, Official Bench Wrapper & Packager)
```text
You are M2 (Co-Lead). Read AGENTS.md, docs/SPEC_SHEET.md, and skyfleet/engine.py.
Commit prefix: `[Claude]` or `[Codex]`. Branch: `feat/m2-harness`.

Owned files ONLY: `tools/stress_gen.py`, `tools/bench.py`, `tools/pack.py`, `synthetic_scenarios/synthetic/**`, `synthetic_scenarios/adversarial/**`, `scripts/**`.
DO NOT TOUCH: `skyfleet/**, scenarios/**, run.py, bot.py, viewer/**`, `submissions/team_bot.py`, `docs/**`.

Tasks:
1. Expand `tools/stress_gen.py` to generate realistic private-proxy scenarios matching `skyfleet/engine.py` schema (145–205 orders, tight budgets 680–1000, heavy cargo bursts, 1-pad bottlenecks, rotating blackouts, strong shifting winds, 2–3 surging storms, overlapping NFZs, hub-and-spoke relay layouts, large late recon zones).
2. Keep `tools/bench.py` running the REAL official `skyfleet` engine + AST security check + computing exact `0.70*Avg + 0.30*Min` for `public` (4 maps), `synthetic` (7+ private-proxy maps), and `adversarial`.
3. Ensure `tools/pack.py --verify` copies `submissions/team_bot.py` -> `dist/DD-2026-E1056459.py` and runs `run.py --bot ... --check --all`.
Verify: `python3 tools/bench.py --bot bot.py --suite all`.
```

---

## `M3` — Core Controller Builder (`submissions/team_bot.py` — Single File!)
```text
You are M3 (Core Controller Builder). Read AGENTS.md, docs/SPEC_SHEET.md, GLOSSARY.md, and skyfleet/{helpers,engine,scoring,security}.py.
Commit prefix: `[Claude]` or `[Codex]`. Branch: `feat/m3-solver`.

Owned files ONLY: `submissions/team_bot.py` (MUST stay a single self-contained AST-safe Python file!).
DO NOT TOUCH: `skyfleet/**, scenarios/**, run.py, bot.py, viewer/**`, `tools/**`, `scenarios/**`, `docs/**`.

Build `SkyFleetController` incrementally (bench + log after each milestone!):
- **v1 (Target 20:00 — Safety + Wind + Avoidance + Smart Charge + Scoring):**
  1. Adaptive `select_fleet(config)`: place `HEAVY` first, then `RUNNER`, then `SCOUT` (enables 0-tick `UNLOAD -> LOAD` relays!). Scale mix by `fleet_budget`, hub pad counts, `initial_recon_zones`, and wind/storm profile. Never exceed `budget` or `max_fleet_size`.
  2. Exact wind-compensated `MOVE` steering (`0.35 * wind`) + circle-tangent detour around active/imminent NFZs and storms (forecast `storm` motion `vx + 0.15*wind.vx` and surge ramp!).
  3. **Zero-crash Safety Shield:** simulate exact drain for next step + return to nearest powered hub + safety margin (including anti-kamikaze check before airborne `DELIVER`!). Target `crashes == 0`, `nfz_violations == 0`, `invalid_actions == 0`.
  4. **Blackout & Pad-Aware Charging:** leave/charge before `WARNING` blackout, pick best powered hub with spare pads, never sit on `OUTAGE` hubs.
  5. **Value/Tick + Perishable + Slack Assignment:** prioritize `CRITICAL=4 / URGENT=2 / STANDARD=1`, freshness decay, deadline feasibility (don't chase impossible orders!), and early-bonus slack.
- **v2 (Target 21:00 — Multi-Order Batching + Recon + Relay Transfers):**
  6. Multi-order bundling at hub (2–4 orders heading in same sector within `max_payload` + battery loop) with TSP/nearest-deadline drop order.
  7. Early `SCOUT` recon zone sweep (`sensor_radius=160`) to unlock hidden orders ASAP.
  8. Hub-to-hub relay (`UNLOAD` at closer powered forward hub when beneficial for `HEAVY -> RUNNER/SCOUT` same-tick handoff).

Strict AST rules: plain `list` returns, NO `os`/`sys`/`open`/`eval`/`exec`/dunders/dynamic `getattr`, deterministic only, stay well inside 5s init / 30s total / 2s tick limits.
Verify: `python3 run.py --bot submissions/team_bot.py --check --all && python3 tools/bench.py --bot submissions/team_bot.py --suite all`.
```

---

## `M4` — Generalization, Edge-Case Breaker & Viewer v2 Replays
```text
You are M4 (QA, Generalization & Video Assets). Read AGENTS.md, docs/SPEC_SHEET.md, docs/DEBUGGING_AND_TOOLING.md, and docs/VIDEO_STORYBOARD.md.
Commit prefix: `[Gemini]` or `[ChatGPT]`. Branch: `feat/m4-qa-viz`.

Owned files ONLY: `tools/sweep.py`, `tools/visualize.py`, `runs/**`.
DO NOT TOUCH: `skyfleet/**, scenarios/**, run.py, bot.py, viewer/**`, `submissions/team_bot.py`, `docs/**`.

Tasks:
1. Run `tools/sweep.py` on 15–30 unseen random private-proxy seeds (`0.70*Avg + 0.30*Min`); hunt the single worst map (remember Min counts 30% of Private Final!), crashes, NFZ hits, invalid actions, pad deadlocks, blackout starvation, and CPU spikes (>100 ms/tick).
2. Save Viewer v2 replay JSONs for Compare Mode (`run.py --bot bot.py --scenario ... --save-replay runs/base_*.json` and same for `team_bot.py`) showing dramatic hazard avoidance, recon unlock, relay handoff, and blackout diversion.
3. Run `tools/visualize.py` to generate crisp `runs/comparison_chart.png` (Baseline vs v1 vs Final across public & synthetic + min score markers) for the 3–5 min video.
```
