# TEAM_GUIDE.md — Team Workflow for Decode the Storm (Forked Repo)

This repository is the team fork (`Al-mizan/decode-the-storm-JU_Token_Sesh`) of `tahfimism/decode-the-storm` (Engine `2.1.0`).
**Official files (`skyfleet/`, `scenarios/`, `run.py`, `bot.py`, `viewer/`, `README.md`, `docs/{API_REFERENCE,DEBUGGING_AND_TOOLING,RULES_AND_SCORING}.md`, `Decode_the_Storm_Final_Round_Guide.pdf`) are kept 100% untouched.**

- **Single submission file:** `submissions/team_bot.py` → packaged to `dist/DD-2026-E1056459.py`
- **Official starter baseline:** `bot.py` (`151.51` Public Final — do not edit!)
- **Private-proxy & adversarial maps:** `synthetic_scenarios/{synthetic,adversarial}/`
- **Team docs:** [HACKATHON_MASTER_PLAN.md](HACKATHON_MASTER_PLAN.md) · [AGENTS.md](AGENTS.md) · [SPEC_SHEET.md](docs/SPEC_SHEET.md) · [ARCHITECTURE_V1_V2.md](docs/ARCHITECTURE_V1_V2.md) · [DAY_OF_PROMPTS.md](docs/DAY_OF_PROMPTS.md) · [ISSUES.md](docs/ISSUES.md) · [DECISION_LOG.md](docs/DECISION_LOG.md) · [VIDEO_STORYBOARD.md](docs/VIDEO_STORYBOARD.md) · [GLOSSARY.md](GLOSSARY.md)

## Quick Commands

```bash
# 0. One-time per teammate after cloning
bash scripts/init.sh

# 1. Official AST security, determinism, timing & public score check
python3 run.py --bot submissions/team_bot.py --check --all

# 2. Benchmark baseline vs team_bot across public (4) + synthetic (8) + adversarial (3)
python3 tools/bench.py --bot bot.py --tag baseline --suite all
python3 tools/bench.py --bot submissions/team_bot.py --tag team_bot --suite all

# 3. Unseen-seed worst-case sweep
python3 tools/sweep.py --bot submissions/team_bot.py --seeds 12

# 4. Launch official Viewer v2 (press V for Presentation Mode)
python3 run.py --bot submissions/team_bot.py --scenario pub_04_frontier_relay --view

# 5. Export comparison chart & package verified single-file submission
python3 tools/visualize.py
python3 tools/pack.py --team-code DD-2026-E1056459 --verify
```

*(Note: Official `README.md` stays untouched for clean `upstream` diffs.)*
