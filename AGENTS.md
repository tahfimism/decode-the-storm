# AGENTS.md — Canonical Rules for Decode the Storm (Final Round)

Read this file first before planning, editing, or reviewing code. Applies to **Claude Code**, **Antigravity / Gemini**, **Codex**, and **ChatGPT**.

## 1. Mission & Scoring Priorities (60 / 10 / 30)

**Decode the Storm** — Engine `2.1.0` (`skyfleet/`). **5 hours (`18:00–23:00`, Code Freeze `22:00`).**

- **60% Private Hidden Scenarios (7 maps):** `Private Final = 0.70 * Avg(7) + 0.30 * Min(7)` (max base `600` + uncapped `early_bonus`). **Zero crashes, zero invalid drafts, zero timeouts, strong worst-case map (`Min(7)` matters 30% of private!).**
- **10% Public Scenarios (4 maps):** `Public Final = 0.70 * Avg(4) + 0.30 * Min(4)` (sanity & baseline). **Never hardcode hub IDs, coordinates, or map-specific constants.**
- **30% Explanatory Video (3–5 min, English, own voice — NO AI voiceovers):** Strategy & Trade-offs (`35%`), Replay Walkthrough (`30%`), Generalization & Edge Cases (`20%`), Clarity & Honest Limitations (`15%`).

## 2. Hard Official Sandbox & Submission Rules

- **SINGLE `.py` file only** (`submissions/team_bot.py` → packaged as `dist/DD-2026-E1056459.py` at upload) defining `class SkyFleetController` with `__init__(self, config)`, `decide(self, state)`, and optional `select_fleet(self, config)`.
- **NO C++ / NO multi-file imports / NO `subprocess` / NO `os`/`sys`/`open`/`pathlib`.** (Only allowed imports: `__future__`, `math`, `heapq`, `collections`, `itertools`, `statistics`, `random`, `dataclasses`, `typing`, `functools`, `bisect`, `copy`, `enum`, `json`, `numpy` safe subset, `skyfleet.helpers` via `from ...` or `as` alias.)
- **NO dynamic `getattr`, NO dunder/frame attrs, NO naming any variable `open`/`eval`/`exec`/`compile`/`locals`/`globals`/`vars`.**
- **MUST return a plain `list`** from both `select_fleet()` (or `None`) and `decide()` (never a `tuple`).
- **Deterministic** across repeated runs (`random.Random(seed)` only if randomness used).
- **Runtime limits:** `load + select_fleet + __init__ <= 5,000 ms` CPU; total `decide()` `<= 30,000 ms` CPU (`125 ms/tick` avg); single tick wall-clock `<= 2,000 ms`.
- **DO NOT MODIFY** anything inside `skyfleet/` or `scenarios/`.

## 3. Winning Strategy Reminders (From Actual `engine.py` & `scoring.py`)

1. **Zero crashes = +125 pts instantly** (starter `bot.py` crashes 8–10 drones → `fleet_safety = 0.0`!). Always simulate exact movement/wind/storm/NFZ drain + `+margin` before every `MOVE` or airborne `DELIVER`.
2. **Draft order = tick execution order** (`D01, D02, ...`). Placing `HEAVY` before `RUNNER`/`SCOUT` enables **0-tick `UNLOAD` → `LOAD` hub relays**!
3. **Hidden recon orders count in the denominator** even if never scanned — sweeping `recon_zones` early with a `SCOUT` (`sensor_radius=160`) unlocks free value!
4. **Efficiency is asymptotic** (`eff_raw / (eff_raw + 32.0)` × `coverage_factor` capped at `30%` delivered). Multi-order batching + tailwind awareness + avoiding storm (`2.4x` drain!) and NFZ (`+6.0` drain + `5%` safety penalty!) drives `delivery_value`, `ontime_sla`, `energy_efficiency`, AND `fleet_safety` simultaneously.
5. **Whiteboard-explainable code:** Keep every kept heuristic clean, readable, and logged in `docs/DECISION_LOG.md` for the 30% video.

## 4. Strict Single-Owner File Matrix (Zero Overlap)

- **`M1` (Captain — Spec, Architecture, Governance, Video Script):** `HACKATHON_MASTER_PLAN.md`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `GLOSSARY.md`, `docs/**`, `.agents/skills/**`, `.claude/skills/**`, `.github/**`.
- **`M2` (Co-Lead — Official Harness Wrapper, Private-Proxy Generator & Sandbox Gate):** `tools/{bench,stress_gen,pack}.py`, `synthetic_scenarios/synthetic/**`, `synthetic_scenarios/adversarial/**`, `scripts/**`, `.githooks/pre-push`, `.gitignore`, `.editorconfig`.
- **`M3` (Core Controller Builder — Single Submission File):** `submissions/team_bot.py` *(single self-contained file!)* + read-only `bot.py` copy of starter `bot.py`.
- **`M4` (Tuning, Ablation, Edge-Case Breaker & Viewer Replays):** `tools/{sweep,visualize}.py`, `runs/**` *(saved Viewer v2 replay JSONs, Compare Mode clips, charts)*.
- **READ-ONLY:** `skyfleet/**, scenarios/**, run.py, bot.py, viewer/**` (official `decode-the-storm` repo — never edit!).

## 5. Multi-Agent Git & Verification Gate

- Short-lived branches (`feat/m3-batching`); prefix commits `[Claude]`, `[Gemini]`, `[Codex]`, or `[ChatGPT]`.
- Merge gate:
  ```bash
  python3 scripts/sync_skills.py --check
  python3 run.py --bot submissions/team_bot.py --check --all
  python3 tools/bench.py --bot submissions/team_bot.py --suite all
  ```
