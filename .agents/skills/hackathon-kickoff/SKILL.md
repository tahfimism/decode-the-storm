---
name: hackathon-kickoff
description: "Single T-10m/T+0 kickoff skill for a 5-hour autonomous algorithm & simulation hackathon. Reads the problem PDF/statement, fills docs/SPEC_SHEET.md, freezes src/interface.py, picks the cleanest explainable algorithm archetype, splits zero-overlap M1-M4 work, populates docs/DAY_OF_PROMPTS.md with zero placeholders, and drafts 4 GitHub issues."
---

# Hackathon Kickoff (5h Autonomous Algorithm Finale)

Run **alone** at `T-10m → T+0` (`5:50–6:00 PM`) as **`M1` (Captain)**. Zero speculative code until this finishes.

## Inputs Required

1. Full problem statement text (run `pdftotext problem.pdf -` if PDF).
2. Scoring formula, hard constraints, allowed languages/libraries, time/memory limits, submission format, and video rules.

## Mandatory Outputs (Do All 6 in One Pass)

1. **Fill `docs/SPEC_SHEET.md` completely:**
   - Exact I/O format (CLI stdin/stdout, file path, Python API, or interactive tick protocol).
   - State / Observation / Action / Termination rules (full vs partial observability, noise/delay).
   - Exact scoring objective, tie-breakers, and disqualifying hard-fail conditions.
   - Allowed language(s) (Python stdlib? numpy/scipy? C++20?), CPU/RAM, per-step/per-scenario timeout.
   - Parameter ranges hinting at the **60% private scenarios** (max `N`, extreme density, zero/empty/infeasible edge cases).
   - Submission packaging format + video duration / required elements.
2. **Select the cleanest explainable algorithm archetype** from `docs/ALGO_CHEATSHEET.md` (and explain in 3 lines why it beats simpler & more complex alternatives). Do **not** pick rushed black-box RL/deep nets unless explicitly required.
3. **Update `GLOSSARY.md` (lazily, via `domain-modeling` format)** only if the PDF introduces non-obvious domain terms that `M1–M4` must name identically.
4. **Freeze `src/interface.py`** with exact dataclasses/schemas matching the PDF (`Scenario`, `State`, `Action`, `TraceStep`, `Budget`, `RunResult`). Keep `src/safety.py` aligned with hard constraints and ~80% anytime wall-clock cutoff.
5. **Populate `docs/DAY_OF_PROMPTS.md` with ZERO placeholders** for every member (`M1`, `M2`, `M3`, `M4`) covering the 5-hour clock (`6:00–11:00 PM`, code freeze at `10:00 PM`): exact owned files, explicit `DO NOT TOUCH`, skill paths, verification commands, commit tag, and done criteria.
6. **Draft 4 GitHub Issue bodies** (matching `.github/ISSUE_TEMPLATE/task-slice.md` and `docs/agents/issue-tracker.md`) — one each for `M1`, `M2`, `M3`, `M4`.

## Hard Rules

- Never optimize solely for public scenarios (10%). Always mandate a `synthetic/` + `adversarial/` private-proxy suite (60%).
- Keep every sub-task explainable in plain English for the 30% video explanation.
- Do not install packages or edit files outside `M1`'s ownership block (except posting exact 3-line interface handoff notes for `M2`/`M3`/`M4`).
