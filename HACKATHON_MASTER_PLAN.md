# HACKATHON_MASTER_PLAN.md — Decode the Storm (`5h` Final Round)

> **Event:** Decode December Final Round · Engine `2.1.0` (`skyfleet/`) · **40 teams** · **5 hours (`18:00 – 23:00`)**
> **Hard Deliverables:** (1) Single Python file `DD-2026-E1056459.py` (`class SkyFleetController`), (2) **3–5 min English explanatory video** (own voice — **no AI voiceovers**).

## 1. Composite Formula (Uncapped > 1000)

- `Private Final = 0.70 * Avg(7 private) + 0.30 * Min(7 private)` (`60%` weight = `600` base + uncapped `early_bonus`)
- `Public Final  = 0.70 * Avg(4 public)  + 0.30 * Min(4 public)`  (`10%` weight = `100` base + uncapped `early_bonus`)
- `Video Score   = video_score_100 * 10.0` (`30%` weight = `300` max)
- `Composite     = 0.60 * Private Final + 0.10 * Public Final + 0.30 * Video Score`

*(Starter `bot.py` scores **`151.51` Public Final** because 8–10 drones crash per map!)*

## 2. Hard Sandbox Constraints (NO C++!)

- Single `.py` file only; AST-checked allowlist (`math`, `heapq`, `collections`, `itertools`, `statistics`, `random`, `dataclasses`, `typing`, `functools`, `bisect`, `copy`, `enum`, `json`, safe `numpy`, `skyfleet.helpers`).
- **Limits:** `init + select_fleet <= 5,000 ms` CPU · total `decide <= 30,000 ms` CPU · single tick wall `<= 2,000 ms` · **100% deterministic**.
- **Never edit** `skyfleet/` or `scenarios/`.

## 3. Team Ownership (`M1–M4`, Zero Overlap)

| Member | Role | AI Pairing | Exclusive Scope |
|---|---|---|---|
| **`M1`** | Captain — Spec, Cut-Line, `DECISION_LOG`, English Video Script | `[Gemini]` / `[Claude]` | `AGENTS.md`, `CLAUDE.md`, `GLOSSARY.md`, `HACKATHON_MASTER_PLAN.md`, `README.md`, `docs/**`, `.agents/skills/**`, `.claude/skills/**`, `.github/**` |
| **`M2`** | Co-Lead — Engine Bench, Private-Proxy Generator, Packager | `[Claude]` / `[Codex]` | `tools/{bench,stress_gen,pack}.py`, `synthetic_scenarios/{synthetic,adversarial}/**`, `scripts/**`, `.githooks/pre-push`, `.gitignore`, `.editorconfig` |
| **`M3`** | Core Controller Builder (`DD-2026-E1056459.py`) | `[Claude]` / `[Codex]` | `submissions/team_bot.py` *(single file!)*, `bot.py` |
| **`M4`** | Unseen-Seed QA, Edge-Case Breaker & Viewer v2 Replays | `[Gemini]` / `[ChatGPT]` | `tools/{sweep,visualize}.py`, `runs/**` |

## 4. Live 5-Hour Schedule (`18:00 – 23:00`)

| Window | Milestone | Exit Gate |
|---|---|---|
| `18:00 – 18:25` | **Setup & Baseline (DONE!)** | Fork `Al-mizan/decode-the-storm-JU_Token_Sesh` checked out, `SPEC_SHEET.md` + `DAY_OF_PROMPTS.md` filled, `bench.py` runs `skyfleet` across public + synthetic |
| `18:25 – 19:00` | **`v1` Zero-Crash Core (`M3`) + 10 Private-Proxy Maps (`M2`/`M4`)** | `crashes == 0`, `nfz == 0`, `invalid == 0`, huge jump over `151.51` |
| `19:00 – 20:15` | **`v2` Batching + Recon + Relay + Wind/Surge Forecast** | Clear lift on `synthetic` `0.70*Avg + 0.30*Min` (not just public!) |
| `20:15 – 21:15` | **Worst-Map Hardening & Unseen-Seed Sweep (`M4` + `M3`)** | Fix worst synthetic/adversarial maps (`Min` = 30% of Private!); cut brittle tweaks |
| `21:15 – 22:00` | **Final Tune, `CODE FREEZE (22:00)` & Replays** | `run.py --check --all` PASS, `pack.py --verify` PASS, Viewer v2 replays + chart ready |
| `22:00 – 22:40` | **Record 3–5 Min English Video (Own Voice!)** | Clean OBS take (Presentation Mode `V` + Compare Mode), legible & checked |
| `22:40 – 23:00` | **Upload `DD-2026-E1056459.py` + Video + Verify** | Download/open both submitted files from portal — done early! |
