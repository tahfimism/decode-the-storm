# ALGO_CHEATSHEET.md — 1-Page Autonomous Algorithm Selector

> Pick the **simplest explainable family** that fits the PDF invariants. Always pair with `src/safety.py` + anytime wall-clock cutoff!

| Problem Pattern | Best First Choice (`v1`) | Strong Upgrade (`v2`) | Common Private-Test Trap |
|---|---|---|---|
| **Single-agent grid / graph navigation** | BFS / Dijkstra / A* (admissible heuristic) | Time-expanded A* (moving obstacles), multi-objective cost | Dead-ends, zero-cost loops, disconnected goals |
| **Multi-agent routing / warehouse / drones** | Prioritized planning w/ reservation table | Conflict-aware replanning / swap-recovery deadlock breaker | Head-on swap collisions, narrow 1-cell corridors |
| **Task dispatch / matching / assignment** | Greedy nearest-feasible + slack | Hungarian (`linear_sum_assignment` / min-cost matching) or regret insertion | Starving distant tasks, ignoring return-to-depot cost |
| **Scheduling / battery / capacity / deadlines** | Earliest-Deadline-First (EDF) + feasibility check | Beam search or Large Neighborhood Search (destroy & repair) | Running out of battery mid-route, zero-slack bursts |
| **Online control / partial observability / noise** | Finite State Machine + safety shield | Receding-horizon MPC (plan `H`, act 1, replan) + EMA/Kalman filter | Oscillation/jitter, reacting to 1-step sensor spikes |
| **Large combinatorial optimization (fixed input)** | Constructive greedy + local swaps (2-opt / relocate) | Anytime Simulated Annealing / Tabu / LNS (stops at 80% budget) | Unbounded loops timing out on `max_scale` |

## Universal Guardrails (Win the 60% Private Score)

1. **Guaranteed Legal Fallback:** Before returning any action, validate legality against hard constraints. If invalid or empty, fall back to a deterministic safe action (wait, brake, return to charger, safe legal neighbor).
2. **Anytime Cutoff:** Poll `budget.should_stop()` inside iterative loops (default: **80%** of allowed wall-clock time). Save `best_valid_solution` whenever improved.
3. **Anti-Oscillation:** Detect repeated states (`state_hash` visited recently) and break ties deterministically or force an escape move.
4. **Coarse Principled Weights:** Normalize terms by problem scale (e.g., distance / max_dist, battery / capacity) so parameters transfer across small `N=10` and huge `N=500` scenarios.
5. **Avoid Rushed Black-Box RL/Deep Nets:** Hard to converge reliably across unseen distributions in 3 hours and hard to defend cleanly in the 30% video.
