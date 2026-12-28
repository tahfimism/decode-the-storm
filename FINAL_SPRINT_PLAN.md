# Decode the Storm — Four-person final sprint

**28 December 2026 · Dhaka time · Code freeze 22:00 · Submission deadline 23:00**

**Decision:** Protect the tested controller. Challenge it with one assignment experiment and one charging experiment. Use independent seven-map comparisons to choose the submission by **21:25**. Prepare the video in parallel from the start.

## Start here

| Member | First action | First handoff |
|---|---|---|
| **M1 — Captain and video** | Confirm team code, portal rules, narrator and upload owner. Pin the fallback revision. | By 19:30, share the revision and a four-minute outline with M2–M4. |
| **M2 — Test scenarios and release** | Confirm the checkout contains the current controller and all 17 fixed maps. Run the official checks and benchmark. | By 19:35, give M3 the comparable baseline and M4 the scenario manifest. |
| **M3 — Controller** | Trace missed critical orders on the weakest maps. Identify which were feasible before a drone took a different job. | By 19:35, give M1 and M4 one concrete missed assignment and the proposed fix. |
| **M4 — Independent evaluation and replays** | Finish current QA, share existing failures and reserve fresh seeds for the blind test. | By 19:30, give M3 reproducible development cases and M1 two candidate replay moments. Keep blind cases private. |

If starting late, shorten development and drop optional experiments first. Keep the selection, freeze and upload times.

## Baseline and priorities

GitHub `main` at [`a6891fb`](https://github.com/Al-mizan/decode-the-storm-JU_Token_Sesh/commit/a6891fb6cb0309453c0c91650c933f9c6f4fdea4) contains the same controller file as M3 commit `46cd17b` and M2's updated maps. Use this combination for comparisons. The local M3 branch still has the earlier map set. Record both the controller revision and the suite revision on every result.

| Fixed suite | Maps | Final | Average | Minimum | Weakest map |
|---|---:|---:|---:|---:|---|
| Public | 4 | 641.76 | 659.94 | 599.33 | Frontier Relay |
| Synthetic | 10 | 569.69 | 608.77 | 478.49 | Relay Under Blackout |
| Adversarial | 3 | 536.46 | 542.71 | 521.90 | Sequential Blackout Wave |

These are planning measurements from the official engine. M2 should reproduce them with the integrated harness before comparing changes. The earlier 15-map results of 630.43 synthetic and 527.19 adversarial used different maps. Keep those results out of the final comparison chart.

**Why these experiments?** Relay Under Blackout delivered 68 of 182 orders, 59 on time. NFZ Corridor Wall delivered only 2 of 15 critical orders heavier than 7.5 kg. Pad Famine accumulated 190 drone-ticks waiting for pads. These figures identify where to investigate. M3 and M4 should distinguish avoidable losses from orders that were already infeasible.

Private maps carry 60%, video 30% and public maps 10%. A five-point improvement on the 100-point video rubric adds 15 composite points, equivalent to 25 Private Final points. Protect rehearsal time.

## Parallel work and deadlines

| Dhaka time | M1 | M2 | M3 | M4 |
|---|---|---|---|---|
| Now–19:35 | Confirm submission logistics and baseline | Verify fallback and fix the comparison sets | Diagnose missed orders | Finish QA, reserve holdout, identify clips |
| 19:35–20:10 | Draft strategy explanation and test audio | Prepare combined hazard cases | Build and measure experiment A | Compare A against fallback on development cases |
| 20:10–20:40 | Log results and rehearse with provisional footage | Check timing, invalid actions and worst cases | Test B independently, combine only if justified | Compare B and any combined candidate on validation cases |
| 20:40–20:50 | Select one challenger with the team | Confirm exact files, suite and fallback | Hand off a fixed candidate revision | Verify both controllers run on identical inputs |
| 20:50–21:25 | Review evidence and decide by 21:25 | Independently rerun fixed suite and safety checks | Investigate failures without tuning on blind maps | Run the blind comparison once and report results |
| 21:25–22:00 | Finalize script and rehearse | Package and verify the chosen file | Review submitted source and explain trade-offs | Regenerate final replays and chart from selected revision |
| 22:00–22:40 | Record and review English narration | Verify filename, bytes and portal readiness | Check technical accuracy of narration | Capture Viewer footage, edit and check playback |
| 22:40–23:00 | Upload both files and save receipt | Verify uploaded controller | Confirm uploaded revision | Verify uploaded video plays with audio |

## Individual briefs

### M1 — Captain, evidence and video

**Own** `docs/**` and the final selection decision. Keep [the decision log](docs/DECISION_LOG.md) and [storyboard](docs/VIDEO_STORYBOARD.md) aligned with the chosen revision.

- Log each experiment's hypothesis, revision, suite, average, minimum, safety counts, CPU, worst tick, and keep/reject reason. Include one failed experiment worth explaining.
- Build a four-minute story. Spend 60 seconds on strategy and trade-offs, 90 on real replay decisions, 60 on unseen-map evidence, and 30 on limitations and honest AI credit.
- Show an actual choice, its alternative and the consequence. Planned relays were rejected in earlier tests. Describe them as a rejected idea unless the selected controller actually performs them. Verify every fleet, hazard and scoring claim against the code and replay.
- Use a teammate's own English voice. No AI narration. Check duration is 3–5 minutes, text is readable and audio is clear. Aim to finish uploading by 22:50, leaving ten minutes for recovery.

### M2 — Scenario design, reliability and packaging

**Own** `tools/bench.py`, `tools/stress_gen.py`, `tools/pack.py`, `scripts/**` and generated scenario families. Reuse existing tools where possible.

- Preserve the 17 fixed maps. Generate additional cases separately. Vary layouts, hub IDs, budgets, pad counts and order mixes. Include overlapping outages, isolated depots, heavy bursts, shifting winds, surges, overlapping NFZs and late recon.
- Coordinate distinct development, validation and blind sets with M4. Confirm that changing the seed also varies the layouts under test. Keep every comparison paired on identical inputs.
- Run release checks on the actual selected artifact. Send M1 the exact revision, filename, verification result and file comparison. Keep the verified fallback available until upload succeeds.

### M3 — Controller experiments

**Own only** `submissions/team_bot.py`. Preserve one deterministic, sandbox-safe file. Keep all official files read-only. Use the existing wind, storm, NFZ, battery and landing checks for every candidate route.

**A. Coordinate assignments at each hub.** Begin with the existing feasible singles and pairs. For each docked drone, estimate the loss if its best trip is claimed and it has to take its next-best option. Assign the highest-loss choice first, remove overlapping orders, and repeat. Try one bounded swap if it improves total predicted value. Compare against the existing smallest-payload-first rule. Measure on-time critical reward, especially heavy cargo, plus total score and CPU.

**B. Predict pad waits and outages.** Compare launching now with charging long enough to serve a valuable order. Estimate pad availability using returning drones, battery ratios and visible blackout windows. Include waiting time in deadline and freshness estimates. Compare powered alternatives while retaining a safe emergency landing. Measure waiting ticks, missed deadlines, empty flight and score.

**Only if time remains before 20:40**, choose one follow-up from the failure data. Test fleet mix using observable budget, hub separation and pad scarcity, or try bounded extra waypoints for overlapping hazards. Skip broad relay searches, larger batches and rewrites unless new evidence identifies a specific failure they solve. Never hardcode map identifiers or future orders.

Hand M4 a fixed revision for each candidate. Report A and B separately before considering A+B. Keep the fallback if there is no clear winner.

### M4 — Independent evaluation and replay production

**Own** `tools/sweep.py`, `tools/visualize.py` and `runs/**`. Reuse completed work when the controller and map revisions match.

- Budget 50 development maps, 70 validation maps and 70 blind maps. Freeze groups of seven before seeing scores. Keep blind seeds and layouts away from M3 until candidate selection. If time is tight, reduce the development set first.
- For each candidate, report paired seven-map scores, wins, mean, minimum, 10th percentile, safety counts and runtime. For the worst losses, identify the first consequential decision by map, tick, drone and order. Separate long idle time, pad contention and infeasible trips.
- Export starter and selected-controller replays on the same public map. Bookmark two or three verified events such as a storm detour, a paired delivery or a recon scan. Give M1 the tick, drone, visible label and outcome for each.
- Generate a chart with only matching suite revisions. The existing visualizer scans all `runs/latest_*.json` files, so isolate the final inputs or explicitly filter the tags. Check the resulting image and both replay files before recording.

## Selection rule at 21:25

1. **Safety comes first.** Reject a challenger with a crash, NFZ violation, invalid action or draft, exception, timeout, sandbox failure or nondeterministic replay. If the fallback also fails, prioritize reproducing and correcting that failure.
2. **Compare like with like.** Score each group as `0.70 × mean + 0.30 × minimum`. Average the paired differences across groups. A single aggregate over 70 maps answers a different question from ten rounds of seven.
3. **Proposed team threshold.** Advance a challenger averaging at least +5 points per seven-map group on validation. On blind cases, require a positive average gain, no lower 10th percentile and no unexplained significant worst-map loss. Review any fixed-suite minimum regression. If evidence is mixed, retain the fallback. Never tune on the blind results.
4. **Respect runtime.** Target under 5,000 ms total decision CPU and 200 ms worst tick. Official caps are 5,000 ms for load, draft and initialization, 30,000 ms total decision CPU and 2,000 ms wall time per tick.
5. **Lock one revision.** M1 records the selection. M2 packages it. M4 regenerates evidence from it. After 21:25, allow only critical fixes with a full recheck before the 22:00 freeze.

## Verification commands

Run from the integrated repository root with the selected controller checked out. Give experiments distinct benchmark tags. M4's quick sweep below is for development only. It does not produce the grouped blind report.

```bash
python3 scripts/sync_skills.py --check
python3 run.py --bot submissions/team_bot.py --check --all
python3 tools/bench.py --bot submissions/team_bot.py --suite all --tag selected
python3 tools/sweep.py --bot submissions/team_bot.py --seeds 14 --base-seed 410000
```

M2 sets `TEAM_CODE` to the assigned competition code before packaging. Verify the exact bytes before handing the file to M1.

```bash
python3 tools/pack.py --bot submissions/team_bot.py --team-code "${TEAM_CODE:?Set the assigned team code}" --verify
cmp submissions/team_bot.py "dist/${TEAM_CODE}.py"
```

**Submission:** One verified `<team_code>.py` file and the team's 3–5 minute explanatory video. Confirm both uploaded files and save the receipt.
