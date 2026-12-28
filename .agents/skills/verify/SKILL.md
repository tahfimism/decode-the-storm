---
name: verify
description: "Pre-merge and code-freeze verification gate for Decode the Storm (single-file SkyFleetController): skill parity, official AST/determinism/timing check, full benchmark across public/synthetic/adversarial with 0.70*Avg+0.30*Min, unseen-seed sweep, and single-file packaging."
---

# Verify (`Decode the Storm` Gate)

Run after major solver milestones and at **Code Freeze (`22:00`)**.

## Commands (Run in Order)

1. **Skill Parity:**
   ```bash
   python3 scripts/sync_skills.py --check
   ```
2. **Official Sandbox, AST Security, Timing & Determinism Gate (4 Public Maps):**
   ```bash
   python3 run.py --bot submissions/team_bot.py --check --all
   ```
   Must PASS with zero errors, deterministic replays, `init_cpu <= 5000 ms`, `total_cpu <= 30000 ms`, `max_wall <= 2000 ms`.
3. **Full Multi-Suite Benchmark (`public` + `synthetic` + `adversarial`):**
   ```bash
   python3 tools/bench.py --bot submissions/team_bot.py --suite all --tag team_bot
   ```
   Verify `crashes == 0`, `nfz == 0`, `invalid == 0`, `errors == 0`, and improvement on **both `Avg` and `Min`** (`0.70*Avg + 0.30*Min`).
4. **Unseen-Seed Generalization Sweep:**
   ```bash
   python3 tools/sweep.py --bot submissions/team_bot.py --seeds 15
   ```
5. **Single-File Submission Packager:**
   ```bash
   python3 tools/pack.py --bot submissions/team_bot.py --team-code DD-2026-E1056459 --verify
   ```

## Hard Rules
- Never modify `skyfleet/` or `scenarios/` (keep `git diff upstream/main -- skyfleet scenarios run.py bot.py viewer README.md Decode_the_Storm_Final_Round_Guide.pdf` empty!).
- Record final numbers + rejected ideas in `docs/DECISION_LOG.md`.
- Report concise PASS/FAIL summary + exact `Public Final`, `Synthetic Final`, `Adversarial Final`, `crashes`, `nfz`, `invalid`, `max_cpu_ms`, `max_wall_ms`.
