# M4 · Controller QA and Viewer v2 replay guide

The integrated M3 controller (`c0e34b0`) beat the starter on all 30 holdout maps. The largest remaining risk we observed was lost time at unpowered hubs. On the lowest-scoring map, removing blackouts alone raised deliveries from 59 to 67.

[View the benchmark chart](comparison_chart.png) · [View the holdout chart](holdout_chart.png) · [Download per-map scores](qa/sweep.csv) · [Inspect wait intervals and incidents](qa/sweep.json)

## Benchmark evidence

Scores use the official engine's `0.70 × average + 0.30 × minimum` on each row. All synthetic, adversarial and holdout maps are local proxies. The seven private judging maps remain unknown.

| Suite | Starter | Early v1 (`9099a35`) | Current (`c0e34b0`) | Current minimum |
|---|---:|---:|---:|---:|
| Public · 4 | 151.51 | 574.20 | 631.74 | 590.62 |
| Synthetic · 10 | 92.64 | 514.44 | 562.75 | 484.09 |
| Adversarial · 3 | 56.75 | 480.34 | 528.48 | 507.68 |
| Holdout · 30 | 68.45 | Unmeasured | 523.10 | 482.60 |

The [chart inputs](qa/comparison.json) use matched scenario IDs across the first three suites. The holdout uses seeds 620000–620029 and rotates through six demand and weather profiles with randomized hub locations, pad counts and fleet budgets. The 15- and 25-map checks use the first seeds from the same run.

| Holdout | Average | Minimum | Weighted |
|---|---:|---:|---:|
| First 15 | 541.25 | 482.60 | 523.65 |
| First 25 | 537.52 | 482.60 | 521.04 |
| All 30 | 540.46 | 482.60 | 523.10 |

Across 7,200 ticks, M3 scanned 30 of 30 recon zones and recorded zero crashes, NFZ violations, invalid actions, failed maps or CPU spikes above 100 ms per tick. The [starter](qa/baseline/sweep.json) had 192 crashes and 183 NFZ violations. The highest measured M3 CPU times were 62.5 ms for one decision and 1,718.75 ms for a map's decisions. Peak tick wall time was 28.179 ms. Windows process CPU readings are coarse and timing varies by machine.

## Where the controller lost time

- **Worst map** — [Urban Night, seed 620009](qa/worst_scenario.json). D01_H sat at offline A39 over ticks 71–97 and 190–224, starting those intervals with 3.7% and 6.8% battery respectively. The controller delivered 59 of 146 orders. A useful M3 experiment is to rank return hubs by expected power and available pads at arrival, then repeat the same sweep.
- **Charging queues** — 25 maps had a pad wait of at least five ticks. The longest lasted 17 ticks at B30 on seed 620008 (D01_H, ticks 45–61). Across 2,490 waiting drone-ticks, 19 waits were still open at tick 239. The replay ends there, so permanent deadlock cannot be established.
- **Blackouts** — Zero charging requests returned `NO_POWER`. On 23 maps, drones with less than full battery stayed docked at offline hubs for at least five ticks. There were 2,190 such drone-ticks in total. The longest interval lasted 60 ticks at B40 on seed 620027 (D02_R, ticks 89–148). It began at 88.8% battery. Some waits may be intentional. The five-tick threshold is a QA warning.

### Single-map sensitivity check

Each rerun used a temporary copy of seed 620009. These results stay outside the benchmark. Removing blackouts gave the largest individual improvement, **+62.15**. The effects interact and cannot be added together.

| Removed from the map | Deliveries | Score |
|---|---:|---:|
| Nothing | 59 | 482.60 |
| NFZs | 61 | 497.85 |
| Storms | 62 | 500.72 |
| Blackouts | 67 | 544.75 |
| All three | 67 | 539.13 |

## Viewer v2 recording cues

Open [viewer/index.html](../viewer/index.html) locally. Load the starter file first, enable Compare Mode and select its matching team file. Both sides contain ticks 0–239. The `final_*` filenames identify the team slot for the measured M3 revision. A later code-freeze submission will need a fresh run.

| Replay pair | Scores, starter → team | What to follow |
|---|---:|---|
| Frontier Relay · [starter](base_pub04.json) / [team](final_pub04.json) | 100.22 → 590.62 | At tick 41 D08_S reveals eight orders. Follow HO004 and HO007 from the paired pickup at 45 to drops at 53 and 56. Deliveries rise from 15 to 70 and crashes fall from 10 to zero. |
| Cold Chain Surge · [starter](base_pub03.json) / [team](final_pub03.json) | 215.88 → 679.15 | D08_S scans R1 at 47. The starter scans at 151. Follow HO004 and HO005 to on-time delivery at 73 and 76. |
| Mountain Frontier · [starter](base_frontier.json) / [team](final_frontier.json) | 13.63 → 514.57 | Seed 620019 is the starter's worst case. Watch NFZ-1 over ticks 35–39. On the team side D04_R detours with O139 and delivers at 55. NFZ hits fall from 25 to zero. |
| Coastal Gale · [starter](base_diversion.json) / [team](final_diversion.json) | 132.41 → 563.39 | Follow D07_S. At 86 it targets B28. At 87 the hub loses power and the drone switches to C58. It begins charging at 98. |
| Urban Night · [starter](base_worst.json) / [team](final_worst.json) | 83.63 → 482.60 | Show the low-battery waits at A39 on seed 620009 to explain the remaining weakness. |
| Cargo recovery · [starter](base_recovery.json) / [team](final_recovery.json) | 151.83 → 555.45 | D01_H unloads HO001 at B60 at 55. D02_R picks it up there at 62 and delivers at 80. This is delayed reassignment at the original hub. |

**Same-tick relay demonstration.** Neither controller performed a same-tick handoff in the 30-map sweep. For an engine demonstration only, compare [starter](base_frontier.json) with [Scripted QA drill](qa/engine_drill.json). The drill scripts actions directly in the official engine. At tick 16 D01_H unloads O087 at J and D02_R takes it that tick. It arrives at tick 30. Keep the scripted label visible. The drill is excluded from all controller results.

Viewer previews at 1920 × 1080 · [Frontier Relay](qa/viewer_pub04.png) · [NFZ detour](qa/viewer_frontier.png) · [Scripted drill](qa/viewer_drill.png)

## Reproduce from the repository root

Use Python with the project dependencies. Chart rendering also requires Pillow. To redraw both charts from the checked-in data, run `python tools/visualize.py --snapshot --holdout`.

```sh
python scripts/sync_skills.py --check
python run.py --bot submissions/team_bot.py --check --all
python tools/bench.py --bot bot.py --suite all --tag baseline
python tools/bench.py --bot submissions/team_bot.py --suite all --tag team_bot
python tools/sweep.py --bot bot.py --seeds 30 --base-seed 620000 --ablate-worst --out runs/qa/baseline
python tools/sweep.py --bot submissions/team_bot.py --seeds 30 --base-seed 620000 --ablate-worst
python runs/refresh_replays.py
python runs/qa_drill.py
python -m unittest discover -s runs -p "test_m4.py" -v
```

The commands above refresh both sweep reports and all replays. For a new comparison, benchmark an early controller with `--tag v1` and run `python tools/visualize.py --holdout` before testing. The saved early series used `9099a35:submissions/team_bot.py` with tag `v1_early`. Use `--final final` with a confirmed benchmark tagged `final`. Rendering fresh data replaces the chart inputs. Review the cue ticks and refresh screenshots after a controller change.

Use `--out` for exploratory sweeps to preserve the checked-in data. A failed map scores zero and makes the command exit nonzero. Adding `--strict` also fails on safety incidents, CPU spikes, waits of five or more ticks and waits open at the end. The current run triggers the wait warnings.
