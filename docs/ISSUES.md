# Draft GitHub Issues (`M1`–`M4`) — Decode the Storm

Create once your team GitHub remote is connected (`gh issue create --title ... --body ...`).

---

## Issue 1 — `[M1] Kickoff Specs, Live Decision Log & 3–5 Min Video Script`
- **Owner:** `M1` (Captain) · **Branch:** `feat/m1-docs` · **Label:** `ready-for-agent`
- **Scope:** `docs/**`, `GLOSSARY.md`, `AGENTS.md`, `CLAUDE.md`, `HACKATHON_MASTER_PLAN.md`, `README.md`, `.agents/skills/**`, `.claude/skills/**`.
- **Done criteria:** Every `v0 -> v1 -> v2 -> final` run logged in `docs/DECISION_LOG.md` with exact `0.70*Avg + 0.30*Min` metrics; 20:00 cut-line enforced; 3–5 min English storyboard ready with all 4 rubric sections and zero AI voiceovers.

## Issue 2 — `[M2] Official Engine Bench Wrapper, 7-Map Private-Proxy Generator & Submission Packager`
- **Owner:** `M2` (Co-Lead) · **Branch:** `feat/m2-harness` · **Label:** `ready-for-agent`
- **Scope:** `tools/{bench,stress_gen,pack}.py`, `synthetic_scenarios/{synthetic,adversarial}/**`, `scripts/**`.
- **Done criteria:** `bench.py` executes real `skyfleet` engine + AST check + reports `0.70*Avg + 0.30*Min`; 10+ private-proxy synthetic + adversarial maps covering tight budgets, heavy cargo, 1-pad bottlenecks, rotating blackouts, strong wind, surging storms, relays, and late recon; `pack.py --verify` passes `run.py --check --all`.

## Issue 3 — `[M3] Single-File SkyFleetController (Zero-Crash, Hazard-Aware, Batched, Recon & Relay)`
- **Owner:** `M3` (Core Algorithm Builder) · **Branch:** `feat/m3-solver` · **Label:** `ready-for-agent`
- **Scope:** `submissions/team_bot.py` *(single self-contained AST-safe Python file)*.
- **Done criteria:** Passes `run.py --bot submissions/team_bot.py --check --all` (100% deterministic, well under 5s/30s/2s CPU limits), `crashes == 0`, `nfz_violations == 0`, `invalid_actions == 0`, massively beats starter `bot.py` (`151.51` Public Final) on both public **and** synthetic/adversarial `0.70*Avg + 0.30*Min`.

## Issue 4 — `[M4] Worst-Case Unseen-Seed Sweep, Compare Replays & Video Charts`
- **Owner:** `M4` (QA, Generalization & Visuals) · **Branch:** `feat/m4-qa-viz` · **Label:** `ready-for-agent`
- **Scope:** `tools/{sweep,visualize}.py`, `runs/**`.
- **Done criteria:** `sweep.py` tests 15–30 unseen private-proxy seeds and flags worst-map drops/crashes/CPU spikes; `runs/` holds baseline-vs-final Viewer v2 replay JSONs (ready for `V` Presentation Mode + Compare Mode) and `comparison_chart.png`.
