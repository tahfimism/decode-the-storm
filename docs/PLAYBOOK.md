# PLAYBOOK.md — Minute-by-Minute 5-Hour Execution Guide

> Problem PDF drops at **5:50 PM**. Competition runs **6:00 PM – 11:00 PM** (`300m`). **Code Freeze is hard at 10:00 PM (`T+4:00`).**

---

## 1. Timeline Overview

| Phase | Clock | Offset | Duration | Lead | Exit Gate |
|---|---|---|---|---|---|
| **0. Pre-Read & Kickoff** | `5:50 – 6:00 PM` | `T-10m → T+0` | `10m` | `M1` | `SPEC_SHEET.md`, frozen `src/interface.py`, `DAY_OF_PROMPTS.md`, 4 issues |
| **1. First Push, Hooks & `v0`** | `6:00 – 6:35 PM` | `T+0:00 → T+0:35` | `35m` | `M2` + `M3` | `main` pushed before hooks; `bench.py` runs `public` w/ safe `v0` (`0` violations/crashes) |
| **2. Private-Proxy Stress Suite** | `6:35 – 7:05 PM` | `T+0:35 → T+1:05` | `30m` | `M2` + `M4` | 20–40 seeded `synthetic/` + `adversarial/` cases (max `N`, noise, deadlocks, edge traps) |
| **3. Core Algorithm (`v1` → `v2`)** | `7:05 – 8:45 PM` | `T+1:05 → T+2:45` | `100m` | `M3` + All | Explainable solver beats `v0` on `synthetic` mean + `min`/`p10`; logged in `DECISION_LOG.md` |
| **4. Hardening & Anti-Overfit** | `8:45 – 9:35 PM` | `T+2:45 → T+3:35` | `50m` | `M4` + `M3` | `sweep.py` passes 50–100+ unseen seeds; optional C++ port *only if* speed-bound |
| **5. Freeze, Verify & Assets** | `9:35 – 10:00 PM` | `T+3:35 → T+4:00` | `25m` | `M2` + `M4` + `M1` | `/verify` green; `pack.py --verify` passes; chart + replay video ready; script rehearsed |
| **6. Record Video (30%!)** | `10:00 – 10:40 PM` | `T+4:00 → T+4:40` | `40m` | `M1` + `M4` | 1–2 clean English OBS takes; crisp mic audio & readable code/charts; `ffmpeg` size check |
| **7. Submit + Buffer** | `10:40 – 11:00 PM` | `T+4:40 → T+5:00` | `20m` | `M2` + `M1` | Upload code + video, download/play back to confirm — **done 10–15m early** |

---

## 2. Phase Checklists

### Phase 0 — Pre-Read (`5:50 – 6:00 PM`)
- [ ] Run `pdftotext problem.pdf -` and share key rules with all 4 members.
- [ ] `M1` runs `.agents/skills/hackathon-kickoff/SKILL.md` → fills `docs/SPEC_SHEET.md`, freezes `src/interface.py`, updates `docs/DAY_OF_PROMPTS.md`, drafts 4 GitHub issues.
- [ ] Decide immediately: **Python only** or **Python + C++20 fallback**, and which libraries (if any) are allowed.

### Phase 1 — Harness & Safe Baseline (`6:00 – 6:35 PM`) — **Strict Order**
1. [ ] `M2` swaps toy adapter in `src/simulator.py` to match the PDF exactly and copies official public cases into `scenarios/public/`.
2. [ ] `M2` pushes initial `main` **first** (before `.githooks/pre-push` is enabled, or with `ALLOW_MAIN_PUSH=1`).
3. [ ] All 4 pull `main`, run `bash scripts/init.sh`, and create slice branches (`feat/m?-slice`).
4. [ ] `M3` ships trivial guaranteed-legal `src/baseline.py` (`v0`) + `src/safety.py` guard active.
5. [ ] Gate: `python3 tools/bench.py --solver baseline --suite public` returns `0` errors, `0` violations, `0` timeouts.

### Phase 2 — Private-Proxy Stress Suite (`6:35 – 7:05 PM`)
- [ ] `M2` adapts `tools/stress_gen.py` to emit `easy`, `medium`, `hard`, `max_scale` tiers under `scenarios/synthetic/`.
- [ ] `M4` builds nasty `scenarios/adversarial/` traps (empty/trivial, `N=1`, tight deadlines, blocked corridors, deadlocks, sensor noise, worst-case tie breaks).
- [ ] **Rule:** From this point onward, *never* pick an algorithm because it gained +2% on `public/`.

### Phase 3 — Core Algorithm (`7:05 – 8:45 PM`)
- [ ] `M3` implements `v1` (simplest strong principled method from `docs/ALGO_CHEATSHEET.md`).
- [ ] Run `bench.py` after every meaningful change; log every kept **and rejected** idea in `docs/DECISION_LOG.md`.
- [ ] **`8:00 PM` (T+2:00 Cut-Line!):** If a fancy `v2` idea isn't clearly beating `v1` on `synthetic` `min`/`p10` right now, **cut it** and harden `v1`.
- [ ] Only escalate to `cpp/solver.cpp` if Python exceeds ~60% of judge timeout on `max_scale` **and** `v1` is already correct & clean.

### Phase 4 — Hardening & Anti-Overfit (`8:45 – 9:35 PM`)
- [ ] `M4` runs `tools/sweep.py --seeds 50` (or `100+` if fast) and hunts crashes, loops, deadlocks, and fragile magic thresholds.
- [ ] Confirm anytime cutoff (~80% of time budget) returns a valid legal move when interrupted.
- [ ] Simplify anything hard to explain in English — remember the **30% video**!

### Phase 5 — Code Freeze & Verify (`9:35 – 10:00 PM`)
- [ ] **HARD CODE FREEZE at 10:00 PM** (only P0 crash fixes permitted after 10:00 PM).
- [ ] Run `.agents/skills/verify/SKILL.md` end-to-end.
- [ ] `M4` runs `tools/visualize.py` to render final comparison PNG + side-by-side baseline-vs-final replay MP4/GIF.
- [ ] `M1` finalizes `docs/VIDEO_STORYBOARD.md` from `docs/DECISION_LOG.md` and does 1 timed English read-through.

### Phase 6 — Record Video (`10:00 – 10:40 PM`)
- [ ] Record in OBS (`1080p`, 30 fps, crisp mic, clean desktop, readable font size).
- [ ] 1–2 takes max — clarity and honesty beat slick editing.
- [ ] Verify audio plays, text is legible, length fits cap, and file size fits portal (`ffmpeg` re-encode if needed).

### Phase 7 — Submit & Buffer (`10:40 – 11:00 PM`)
- [ ] Upload exact archive built by `tools/pack.py --verify` + final video.
- [ ] Download/open both submitted artifacts from the portal to prove they are non-empty, uncorrupted, and playable.

---

## 3. Emergency Time-Cut Trigger

If behind schedule at `9:00 PM` (`T+3:00`):
1. Freeze the highest-`min`-score clean solver right now — abandon unfinished `v2` or C++ port.
2. Spend 20m verifying `violations == 0` + `timeouts == 0` + `pack.py --verify`.
3. Protect the **full 40-minute English video window** — never sacrifice 30% video points for +1% algorithm polish.
