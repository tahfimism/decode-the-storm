# PROMPTS.md — Copy-Paste Prompts (`M1–M4`, 5h Autonomous Algorithm Finale)

> At `5:50 PM`, `/hackathon-kickoff` fills all `<brackets>` and writes ready-to-run prompts to **`docs/DAY_OF_PROMPTS.md`**.

---

## Prompt 0 — Kickoff (`M1` Captain, `5:50 – 6:00 PM`)

```text
Read AGENTS.md and .agents/skills/hackathon-kickoff/SKILL.md and execute it now.

Event duration: 5 hours (6:00 PM – 11:00 PM; Code Freeze 10:00 PM).
Scoring: 60% private scenarios | 30% English video (own voice) | 10% public scenarios.
Problem Statement & Rules (extracted via `pdftotext problem.pdf -`):
<PASTE FULL PDF TEXT>

Produce:
1. Completed docs/SPEC_SHEET.md
2. Cleanest explainable algorithm choice (citing docs/ALGO_CHEATSHEET.md) + why it avoids overfitting
3. Frozen src/interface.py (and updated src/safety.py invariants)
4. Zero-placeholder docs/DAY_OF_PROMPTS.md for M1/M2/M3/M4
5. Draft GitHub Issue bodies for M1, M2, M3, M4
```

---

## Universal Sub-Task Prompts

### Sub-Task `.1` — Harness & Safe Baseline (`6:00 – 6:35 PM`)
```text
You are <M1|M2|M3|M4> on branch `feat/<m?>-<slice>`. Commit prefix: `[<Claude|Gemini|Codex|ChatGPT>]`.
Read `AGENTS.md`, `docs/SPEC_SHEET.md`, and `src/interface.py`.
Skill: `.agents/skills/implement/SKILL.md`.

Task `.1`: Implement <exact adapter / baseline / contract check> using pure Python 3.12 stdlib only (no third-party packages unless confirmed in SPEC_SHEET.md).
Owned files ONLY: <LIST>.
DO NOT TOUCH: other members' files. List any needed shared-file changes in 3 lines at the end.

Verify: `python3 tools/bench.py --solver baseline --suite public` (must have 0 errors, 0 violations, 0 timeouts).
```

### Sub-Task `.2` — Private-Proxy Stress & Adversarial Suite (`6:35 – 7:05 PM`)
```text
You are <M2|M4> on branch `feat/<m?>-scenarios`. Commit prefix: `[<Tool>]`.
Read `AGENTS.md` and `docs/SPEC_SHEET.md` (especially private-scenario range clues!).

Task `.2`: Build seeded scenarios targeting the 60% hidden private evaluation:
- Tiers: `easy`, `medium`, `hard`, `max_scale` (M2 in `tools/stress_gen.py` -> `scenarios/synthetic/`).
- Traps: empty/minimal, `N=1`, tight deadlines, deadlocks, bottlenecks, zero-slack, noise, worst-case tie-breaks (M4 in `scenarios/adversarial/`).
Every scenario must be valid under `src/simulator.py` and deterministically seeded.

Verify: `python3 tools/bench.py --solver baseline --suite all`. Report min, p10, mean, max runtime, and violation count.
```

### Sub-Task `.3` — Core Algorithm `v1` (`7:05 – 8:15 PM`)
```text
You are M3 on branch `feat/m3-solver-v1`. Commit prefix: `[<Tool>]`.
Read `AGENTS.md`, `docs/SPEC_SHEET.md`, `docs/ALGO_CHEATSHEET.md`, and `.agents/skills/tdd/SKILL.md`.

Task `.3`: Implement `<CHOSEN_ALGORITHM>` cleanly in `src/solver.py`:
- Pure Python stdlib (unless SPEC_SHEET.md allows numpy/scipy/networkx).
- Wrap all decisions with `src/safety.py` legal-action check + guaranteed fallback + anytime cutoff at ~80% budget.
- Deterministic given seed. Zero hardcoding or magic tweaks for `scenarios/public/`.
- Include a 5-line top-of-file docstring explaining the idea in plain English for our 30% video.

Owned files ONLY: `src/baseline.py`, `src/solver.py` (optional `src/algos/*`).
Verify: `python3 tools/bench.py --solver python --suite all`. Append an exact entry to report back for `docs/DECISION_LOG.md`.
```

### Sub-Task `.4` — Optional C++20 Port (`8:15 – 8:45 PM` · ONLY if Python breaches time budget!)
```text
You are M3 on branch `feat/m3-cpp-port`. Commit prefix: `[<Tool>]`.
Read `AGENTS.md`, `cpp/README.md`, and `src/solver.py`.

Task `.4`: Port the verified Python solver logic faithfully to `cpp/solver.cpp` (`-O3 -std=c++20 -Wall -Wextra`), keeping exact stdin/stdout JSON contract and internal wall-clock anytime cutoff. Do NOT add new unproven heuristics during porting.

Owned files ONLY: `cpp/solver.cpp`.
Verify: `make -C cpp && python3 tools/bench.py --solver cpp --suite all`. Confirm score parity with Python on identical seeds and measure speedup on `max_scale`.
```

### Sub-Task `.5` — Unseen-Seed Anti-Overfit & Simplification (`8:45 – 9:35 PM`)
```text
You are <M3|M4> on branch `feat/<m?>-hardening`. Commit prefix: `[<Tool>]`.
Read `.agents/skills/diagnosing-bugs/SKILL.md` and `.agents/skills/ponytail-review/SKILL.md`.

Task `.5`: Run `python3 tools/sweep.py --seeds 50` (or higher if fast). Hunt worst-case crashes, loops, deadlocks, timeouts, and brittle parameters that win on dev seeds but drop on unseen seeds. Cut dead code and overly complex heuristics that don't move `synthetic` `min`/`p10`.

Verify: `python3 tools/bench.py --solver python --suite all && python3 tools/sweep.py --seeds 50`.
```

### Sub-Task `.6` — Final Verify, Visuals & Video Assets (`9:35 – 10:00 PM`)
```text
You are <M1|M2|M4> on branch `feat/<m?>-final`. Commit prefix: `[<Tool>]`.
Read `.agents/skills/verify/SKILL.md`.

Task `.6`: Execute full verify gate (`sync_skills.py --check`, optional `make -C cpp`, `bench.py --suite all`, `sweep.py`, `pack.py --verify`). Generate comparison chart + baseline-vs-final replay clip via `tools/visualize.py`. Finalize `docs/VIDEO_STORYBOARD.md` (English) from `docs/DECISION_LOG.md`. Report exact commands and PASS/FAIL table.
```

---

## Code Review Prompt (Any PR Before Merge)
```text
Read `.agents/skills/code-review/SKILL.md` and review `main...HEAD` along both Standards (`AGENTS.md`, interpretability, zero-overfit, owned files only) and Spec (`docs/SPEC_SHEET.md`). Keep findings crisp and actionable.
```
