# TEAM_SPLIT.md — 4-Member Ownership, AI Pairing & Sub-Task Budgets

## 1. Exact Ownership (Zero Orphans, Zero Overlap)

| Member | Role | Owns Exclusively | Never Touches |
|---|---|---|---|
| **`M1`** | **Captain** *(Spec, Contracts, Governance, Cut-Line, Video Script)* | `HACKATHON_MASTER_PLAN.md`, `README.md`, `AGENTS.md`, `CLAUDE.md`, `GLOSSARY.md`, `docs/**` (incl. `agents/` & `adr/`), `.agents/skills/**`, `.claude/skills/**`, `.github/**`, `src/interface.py`, `src/safety.py` | `src/{simulator,baseline,solver}.py`, `cpp/**`, `tools/**`, `scenarios/**`, `scripts/**` |
| **`M2`** | **Co-Lead** *(Simulator, Bench, C++ Build, Hooks, Packaging, Primary PR Merger)* | `src/simulator.py`, `scenarios/public/**`, `scenarios/synthetic/**`, `tools/{bench,stress_gen,pack,selftest}.py`, `cpp/{Makefile,README.md}`, `scripts/{sync_skills.py,init.sh}`, `.githooks/pre-push`, `.gitignore`, `.editorconfig` | `src/{interface,safety,baseline,solver}.py`, `cpp/solver.cpp`, `docs/**`, `tools/{sweep,visualize}.py`, `scenarios/adversarial/**` |
| **`M3`** | **Core Algorithm Builder** *(Safe Baseline `v0`, Solver `v1→v2`, Optional C++ Port)* | `src/baseline.py`, `src/solver.py` *(+ optional `src/algos/**`)*, `cpp/solver.cpp` | `src/{interface,simulator,safety}.py`, `cpp/Makefile`, `tools/**`, `scenarios/**`, `docs/**` |
| **`M4`** | **Adversarial QA, Generalization & Video Assets** | `scenarios/adversarial/**`, `tools/{sweep,visualize}.py`, `runs/**` *(selected PNG/MP4/GIF video assets)* | `src/**`, `cpp/**`, `docs/**`, `scenarios/{public,synthetic}/**`, `tools/{bench,stress_gen,pack,selftest}.py` |

> **No SPOF:** Both `M1` and `M2` hold repo admin access. Either **`M2` (primary)** or **`M1` (backup)** clicks Squash & Merge once checks pass.

## 2. Shared-File Change Protocol (Zero Conflicts)

Need a change outside your owned files? Leave a **3-line comment** on your GitHub Issue:
- **Need an interface/safety field (`M1`):** Field name, type, constraint invariant.
- **Need simulator/bench/tier tweak (`M2`):** Scenario field, metric name, or CLI flag.

Batched cleanly at **`6:30 PM`**, **`7:45 PM`**, and **`9:00 PM`**.

## 3. AI Tool Pairing (All Tools Read `AGENTS.md`)

| AI Tool | Entry Point | Best Used For | Commit Prefix |
|---|---|---|---|
| **Antigravity / Gemini** | `AGENTS.md` + `.agents/skills/` | `/hackathon-kickoff`, spec synthesis, visual replay design, adversarial fuzzing ideas, storyboard clarity | `[Gemini]` |
| **Claude Code** | `CLAUDE.md` + `.claude/skills/` | Surgical multi-file solver/simulator slices, C++ port, `/verify`, root-cause debugging | `[Claude]` |
| **Codex / ChatGPT** | `.github/copilot-instructions.md` + `AGENTS.md` + `.agents/skills/` | Isolated algorithm helpers, edge-case generators, unit tests (`tdd`), English video script polish | `[Codex]` / `[ChatGPT]` |

**Mandatory comprehension rule:** Before keeping AI-written code, a human owner must be able to explain (1) the invariant it relies on, (2) why it beats the simpler alternative, and (3) its worst-case failure mode.

## 4. Sub-Task Budget Per Member (`5h` = `300m`)

| Sub-Task | Window | Target | Focus |
|---|---|---|---|
| `.1` | `6:00 – 6:35 PM` | `35m` | Contract check, simulator/baseline/stress setup, first push |
| `.2` | `6:35 – 7:05 PM` | `30m` | Private-proxy suites (`synthetic` + `adversarial`) & initial replay trace |
| `.3` | `7:05 – 8:15 PM` | `70m` | Main algorithm `v1` + unit/edge checks + `DECISION_LOG.md` entries |
| `.4` | `8:15 – 8:45 PM` | `30m` | Targeted `v2` *or* C++ port (only if justified by `bench.py`) |
| `.5` | `8:45 – 9:35 PM` | `50m` | `sweep.py` unseen-seed fuzzing, safety hardening, anti-bloat pass |
| `.6` | `9:35 – 10:00 PM` | `25m` | `/verify`, clean-room `pack.py`, final charts/replays, English rehearsal |
