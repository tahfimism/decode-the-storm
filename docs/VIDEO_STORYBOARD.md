# VIDEO_STORYBOARD.md — 3–5 Min Explanatory Video (English, Own Voice — NO AI Voiceovers)

> **Official Video Rubric (`30%` of Final Round = `300.0` base pts):**
> - **Strategy & Trade-offs (`35%`):** Why you chose fleet composition, routing, energy, batching, and prioritization over alternatives.
> - **Replay Walkthrough (`30%`):** Real Viewer v2 recorded runs (`V` = Presentation Mode, Compare Mode Slot A vs Slot B) showing decisions, hazards, and score outcomes.
> - **Generalization & Edge Cases (`20%`):** Tight budgets, surging storms, NFZs, blackouts, relays, perishables, hidden recon orders on unseen maps.
> - **Clarity & Honest Limitations (`15%`):** Concise delivery, transparent AI workflow, candid weaknesses/failure modes.
>
> **NO AI-generated voiceovers!** Use your own voice (or crisp written captions).

---

## Pre-Recording Checklist (`21:40 – 22:00`)
- [ ] Launch Viewer v2: `python3 run.py --bot submissions/team_bot.py --scenario pub_04_frontier_relay --view` (and load `runs/base_*.json` vs `runs/final_*.json` in Compare Mode).
- [ ] Press **`V`** for Presentation Mode.
- [ ] Record in OBS (`1080p`, `30 fps`, clean audio, no notifications). Keep length **3:45 – 4:30** (safely inside `3–5 min`!).
- [ ] Optional compress if portal caps file size:
  ```bash
  ffmpeg -i raw.mp4 -vcodec libx264 -crf 24 -preset medium -acodec aac -b:a 128k team_video.mp4
  ```

---

## 4-Minute Target Script Structure

### 1. Strategy & Trade-offs (`0:00 – 1:00` · 35% rubric weight)
- **Visual:** 1 clean diagram (`select_fleet` → `Hazard/Wind Predictor` → `Assignment & Batching` → `Zero-Crash Safety Shield`) + `runs/comparison_chart.png` preview.
- **Cover clearly:**
  - Why **zero crashes (`fleet_safety = 125`)** was our #1 priority vs starter `bot.py` (`0.0` safety, `36` crashes on public, `122` crashes & `134` NFZ hits across all `15` benchmark maps — `Public Final 151.51`, `pub_04` worst at `100.22`!).
  - Why `select_fleet` adapts to biome/pads/budget/recon and orders **`HEAVY` before `RUNNER`/`SCOUT`** (enables 0-tick `UNLOAD -> LOAD` hub relays).
  - How our scoring heuristic balances `CRITICAL=4 / URGENT=2 / STANDARD=1`, perishable `freshness`, `early_bonus`, and asymptotic `energy_efficiency` (`eff / (eff + 32)`).

### 2. Live Replay Walkthrough (`1:00 – 2:30` · 30% rubric weight)
- **Visual:** Viewer v2 **Compare Mode** (Slot A = starter `bot.py`, Slot B = final controller) on `pub_04_frontier_relay` or `pub_03_cold_chain_surge` (plus 1 tricky private-proxy run).
- **Point out live with `debug_label`s:**
  1. Exact moment our controller **detours around an active NFZ or surging storm** while starter drains `2.4x` battery and crashes.
  2. **Hub blackout diversion / pre-charge** (`WARNING` → `OUTAGE`).
  3. **Recon scan** unlocking hidden orders + **perishable batch delivery** / **relay handoff**.

### 3. Generalization & Edge Cases (`2:30 – 3:30` · 20% rubric weight)
- **Visual:** `runs/comparison_chart.png` + `docs/DECISION_LOG.md` table showing `0.70 * Avg + 0.30 * Min` across **Public (4)** and **Synthetic Private-Proxy (7+)** + `sweep.py` unseen seeds.
- **Emphasize:** Zero hardcoded hub IDs/coordinates, why `Min` matters (`30%` of Private Final!), zero crashes/NFZ violations/invalid actions, CPU margin vs `5s / 30s / 2s` limits, and 1 rejected tweak that overfit.

### 4. Honest Limitations & AI Workflow (`3:30 – 4:00` · 15% rubric weight)
- **Visual:** Clean 3-bullet summary card.
- **Cover honestly:**
  - **1–2 real limitations** (e.g., myopic tick-by-tick planning vs multi-tick VRP, or surge storm corner case / very tight budget maps).
  - **Transparent AI credit:** How AI coding agents accelerated harness/debugging/tooling, while the team designed, reviewed, tested, and verified every rule and final submission line.
