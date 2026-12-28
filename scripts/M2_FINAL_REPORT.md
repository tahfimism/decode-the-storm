# M2 final local verification · JU Token Sesh

**Recommendation for M1 and M3** — Retain the verified `46cd17b` candidate and its backup for selection. It won every sampled seven-map validation comparison against the earlier controller. Its lowest fixed synthetic score fell 5.60 points, so review the outage case before selecting the competition version. The blind holdout remains unused.

## 1. Git and workspace

Repository `Al-mizan/decode-the-storm-JU_Token_Sesh`. The clean checkout started on `feat/m4-qa-viz` at `76ae82250dd2b21db7734bb4bc63880a78f6cf46`. I created `feat/m2-final-local` at that commit. During the tests a separate fast-forward in the shared checkout advanced HEAD to `b1a344ad6796e0c96682948aa0d93fca237fa5a5`. It brought in updated team documentation and the M3 controller. I preserved those changes and separated the two controller hashes. The 17 fixed map files and official engine were unchanged.

The modified files are `tools/bench.py`, `tools/pack.py`, `tools/stress_gen.py` and `scripts/test_m2.py`. New files under `scripts/` are listed below, plus this report. The initial worktree had no tracked modifications or untracked files. I preserved the existing ignored `dist/TEAM_CODE.py` and the previous benchmark and Viewer files.

The command ledger uses `$E` for the original workstation's local evidence directory. On that machine, locate it with PowerShell.

```powershell
$E = Join-Path ([System.IO.Path]::GetTempPath()) 'm2_final_lp8brid8'
```

The experimental data, local packages and `runs/latest_m2_*.{json,csv}` files are outside version control. Use a fresh directory for new runs.

## 2. Implementation

| Feature | Status | File | Evidence | Remaining limit |
|---|---|---|---|---|
| Seeded generator, isolated generation, validation, manifest | PASS | tools/stress_gen.py | 13 canonical and 13 regenerated cases, 240 engine ticks per isolated case | Local proxies |
| Official sandbox, snapshots, process isolation, timeouts, scoring, export, cache | PASS | tools/bench.py | 17 paired maps, repeated scores, 100 cache hits | Fresh timings require omitting --cache |
| Input matching and evidence protection | PASS | scripts/m2_common.py | Rejects incompatible inputs and different prior outputs | Use a fresh output folder for new experiments |
| Component and order diagnostics | PASS | scripts/score_diagnostics.py | diagnostics.json | Theoretical gaps overlap operational causes |
| Sensitivity and tied minima | PASS | scripts/worst_map_analyzer.py | sensitivity.json | Hypothetical scores |
| Seven-map sampling, disjoint seeds, bootstrap | PASS | scripts/virtual_leaderboard.py | varied/manifest.json and paired reports | Blind evaluation reserved |
| Candidate comparison | PASS | scripts/compare_bots.py | comparison.json and experiments/1/comparison.json | Review threshold of 2 points on the minimum |
| Replay investigation | PASS | scripts/failure_analyzer.py | candidate_review.json, base_review.json, wall_incidents.json | Replay positions rounded, invalid actions aggregated |
| Heavy dispatch and early bonus analysis | PASS | scripts/dispatch_audit.py | audit_*.json | Optimistic screening, route feasibility unproven |
| Controlled mutations | PASS | scripts/mutation_test.py | mutations.json, 30 paired perturbations | Three control seeds |
| Real variant evaluation | PASS | scripts/experiment_runner.py | experiments/experiments.json | No isolated algorithm toggles supplied |
| Team handoffs | PASS | scripts/m2_report.py | final_handoff.json | Local only |
| Exact release packaging | PASS | tools/pack.py | Official check, SHA-256, protected replacement | Team selection pending |
| Regression coverage | PASS | scripts/test_m2.py and scripts/test_m2_final.py | 10 original and 19 additional tests | Windows Python 3.11.9, Python 3.9 grammar checked |

The runner uses the actual official sandbox, engine and scoring functions. The isolated worker retains the final engine instance for read-only order statistics without replay recording. Invalid drafts, controller errors and timing violations count as zero. Invalid scenario inputs stop the evaluation. The official score has a 1,000-point base and up to 60 additional early points. The reference guide's wording about a crash zeroing a map applies to a controller failure. Drone crashes reduce safety and can destroy cargo. The starter still earned 100.22 on Frontier Relay with ten crashed drones. A zero-delivery map gets zero safety. The maximum private contribution of 600 in AGENTS.md is the 60% weighted base, not the scenario ceiling. The engine's composite field names mentioning 750 and 250 are legacy labels. The arithmetic uses 60/10/30.

## 3. Scenario coverage

| Pool | Maps | Seeds | Content fingerprint |
|---|---:|---|---|
| Public | 4 | 202601–202604 | `5d915faec97b81fef624e18e25a30f84f01fb78be4c0acdad5d35e7246b9987a` |
| Synthetic | 10 | 1001–1010 | `8e6cdd9b60d424c66d4f33c9c2158b32ba63d1257a4492d0502f0e990c891cc2` |
| Adversarial | 3 | 5001–5003 | `623564b474cfa3ecab093af81de1950c912e2dd29dd5e02984e8930b83a73296` |
| Development | 30 | 710001–710030 | `86a53ca62137e0dc4906cbb84d9a5c37a554841576f827ae19b2bfb262763ba2` |
| Validation | 20 | 810001–810020 | `a5ce838124b55dba10367ffe84e385c21a12c9e98a19cc707d4612ee8349af3b` |
| Final holdout | 10 | 910001–910010 | `832a3c1bc928122a8e63740ae71fddcc2efd6150523899f62a525e4ef3cdd30d` |

All 60 additional cases passed schema and engine construction checks. Each has distinct hub geometry. Holdout controller runs are **NOT RUN** by design. Development and validation each cover all ten synthetic families. Separate M4 smoke sweep seeds 630000–630014 scored 539.50, average 559.41 and minimum 493.04. The sweep found no safety events, runtime errors or CPU spikes. It found a longest pad wait of 15 ticks and offline standby of 63 ticks. The latter is a screening signal, as voluntary standby is possible.

- Combined fixed fingerprint `34a071097306b7333b485b84ba2fcf1752cceeaf7c49327134e860627eba900d`
- Engine fingerprint `4c19eb4b31b9c1e69e5e8a718be76a573ec4a6e33b954bc27ba782d7c754c377`
- Benchmark version `9f2811c5a80045f351765fe5ec852bbb31ff9356247d6da4472eb3521b1b51ba`
- Per-scenario hashes and characteristics are in `$E/fixed_manifest.json` and `$E/varied/manifest.json`. The initial unvaried-layout pilot under `$E/pool` was superseded. Its development and validation runs straddled the checkout update. All estimates below use the separate varied-layout pool.

## 4. Fixed benchmarks

Max CPU is decision CPU per scenario in milliseconds. Max wall is the slowest single tick in milliseconds. Windows CPU resolution can yield zero for short measurements. Each score is the engine's independent suite aggregation.

| Controller | Suite | Maps | Avg | Min | Max | Final | Worst | Crashes | NFZ | Invalid | Max CPU | Max wall | Errors |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Starter | Public | 4 | 173.49 | 100.22 | 215.88 | 151.51 | pub_04 | 36 | 0 | 0 | 0.00 | 0.067 | 0 |
| Starter | Synthetic | 10 | 109.20 | 54.00 | 169.84 | 92.64 | syn_07 | 76 | 74 | 0 | 15.62 | 0.209 | 0 |
| Starter | Adversarial | 3 | 65.50 | 36.34 | 87.39 | 56.75 | adv_02 | 19 | 18 | 0 | 15.62 | 0.066 | 0 |
| c0e34b0 | Public | 4 | 649.36 | 590.62 | 679.15 | 631.74 | pub_04 | 0 | 0 | 0 | 718.75 | 13.129 | 0 |
| c0e34b0 | Synthetic | 10 | 596.46 | 484.09 | 680.29 | 562.75 | syn_10 | 0 | 0 | 0 | 1250.00 | 20.649 | 0 |
| c0e34b0 | Adversarial | 3 | 537.40 | 507.68 | 571.54 | 528.48 | adv_03 | 0 | 0 | 0 | 1265.62 | 19.929 | 0 |
| 46cd17b | Public | 4 | 659.94 | 599.33 | 686.33 | **641.76** | pub_04 | 0 | 0 | 0 | 437.50 | 10.800 | 0 |
| 46cd17b | Synthetic | 10 | 608.77 | 478.49 | 690.74 | **569.69** | syn_10 | 0 | 0 | 0 | 843.75 | 16.468 | 0 |
| 46cd17b | Adversarial | 3 | 542.71 | 521.90 | 573.74 | **536.46** | adv_03 | 0 | 0 | 0 | 703.12 | 12.356 | 0 |

The largest fixed changes from c0e34b0 were Heavy Cargo +55.16, Super Gale +33.21 and Cold Chain +30.21. The largest regressions were Hub-Spoke Relay −16.36, Hidden Recon −7.58 and Relay Outages −5.60. Multiple controller changes occurred together, so the comparisons cannot isolate a single algorithm.

## 5. Simulated private-proxy analysis

Each trial samples seven different archetypes without replacement, then one instance from each selected family. Both controllers see the same sets. Sampling seed 1129. The real private scenario mix is unknown.

| Pool | Evaluated | Sets | Mean | P5 | P10 | P25 | Median | P75 | P90 | P95 | Worst | Best | SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | 30 | 1000 | 570.74 | 543.59 | 547.78 | 554.52 | 562.86 | 587.53 | 606.34 | 614.04 | 531.06 | 631.95 | 22.30 |
| Validation | 20 | 1000 | 578.39 | 546.97 | 550.03 | 558.43 | 577.47 | 594.67 | 610.40 | 618.06 | 538.31 | 628.00 | 22.17 |

The candidate beat the starter in all sampled sets. No candidate sets fell below 500. No candidate map had a crash, NFZ violation, invalid action or runtime failure. Relay Outages supplied the minimum in 688 development sets and 707 validation sets. The worst individual cases were 710020 at 449.18 and 810010 at 456.86.

Compared with c0e34b0 on the 20 validation maps, the weighted score rose from 551.38 to 561.88. P10 rose from 540.357 to 550.03. All 1,000 paired sampled differences were positive. Mean +13.61, median +13.57, P10 +7.42, smallest +0.94. Individual map 810016 still declined 18.29. The mean individual-map improvement was 12.60, with an exploratory 95% paired bootstrap interval of [6.93, 18.78] over 2,000 resamples of 20 map instances. The overlapping sets do not supply 1,000 independent observations. Shared generators, small pools and fixed archetype diversity limit generalization.

## 6. Score loss and sensitivity

The 10 synthetic maps delivered 891 of 1,707 orders (52.20%). Of those deliveries, 842 were on time and 49 late. Critical fulfillment was 312/474. All 10 zones were scanned, yet only 32/84 hidden orders were delivered. There were 722 expirations. Every synthetic map met the 30% efficiency coverage threshold.

Average points were 236.23 delivery, 127.88 SLA, 102.77 efficiency, 125.00 safety and 16.90 early. Theoretical gaps were 213.77, 122.12, 72.23, 0 and 43.10 respectively. The efficiency curve is asymptotic. Perishable deliveries lost 25,591.89 weighted reward units after accounting for late discounts. Those units are measured against perfect freshness and already affect the component scores. Do not count them again as lost score points.

A hypothetical +25 on the minimum synthetic map would add 9.25 to Synthetic Final. After 62.81 additional points it ties Isolated Depots. In the independent seven-map example, the same +25 adds 10.00 to the unique minimum or 2.50 to a stronger map. These are scoring sensitivities, independent of route feasibility.

Three independent control seeds 720001–720003 produced the following mean changes. Heavier cargo −57.63, lower budget −45.97, rotating outages −41.66, tighter deadlines −37.86, faster decay −33.95, later recon −9.35, fewer pads −6.99, stronger wind −6.92, earlier surges −4.43, longer NFZs −3.73. Budget changes also repair the default fleet. Wind changes storm motion. Moving activation shortens the scan window. The effects cannot be added or treated as expected solver gains.

## 7. Five M3 experiments, ranked

Run the relevant command below from the project root. Compare candidate snapshots with the same fixed suite before adopting anything. These are investigations, not measured solver improvements.

| Priority | Observation and action | Impact evidence | Confidence / effort |
|---|---|---|---|
| 1 | On syn_10, D05_S stood at offline Pass from ticks 74–115 starting at 14.9 battery. Rank return hubs by forecast power and pad availability at arrival, preserving the reserve check. | Outage mutation −41.66. A hypothetical +25 here adds 9.25 to Synthetic Final. | High observation, medium recovery / medium |
| 2 | On syn_10, D01_H was idle at full charge while O002 waited at Junction over ticks 48–64. Evaluate one safe repositioning route for an unserved heavy critical job. | O002 expired after tick 109. Its direct delivery and SLA ceiling is 9.46 map points before displacement costs. | Medium / medium |
| 3 | On adv_02, only 2/15 heavy critical orders arrived. At tick 24 D01_H was docked at H1 with 155 battery while O098 was available there. Recheck route feasibility before declining heavy jobs. | O098 had a 5.50 delivery and SLA ceiling and expired after tick 93. | Medium / medium |
| 4 | On syn_07, compare perishable-first drop order with current batching. Delay loading until departure where feasible. | 5,083.61 weighted decay loss, equivalent to at most 31.12 delivery points at unchanged drop times and perfect freshness. | High measurement, uncertain gain / low |
| 5 | On syn_08, 10/24 hidden jobs arrived. Reprice available jobs at their origin immediately after each scan. | 14 hidden jobs remained undelivered. Delaying activation cost 9.35 on average in separate controls. | Medium / low |

```powershell
python run.py --bot submissions/team_bot.py --scenario synthetic_scenarios/synthetic/syn_10_relay_outages.json
python run.py --bot submissions/team_bot.py --scenario synthetic_scenarios/adversarial/adv_02_nfz_corridor_wall.json
python run.py --bot submissions/team_bot.py --scenario synthetic_scenarios/synthetic/syn_07_cold_chain_blitz.json
python run.py --bot submissions/team_bot.py --scenario synthetic_scenarios/synthetic/syn_08_hidden_recon_surge.json
```

The heavy-job audit screens for idle drones with at least 80% charge and optimistic travel slack. Actual wind direction, storms, future conflicts and return reserve can eliminate the opportunity. For bonus tuning, advancing every eligible on-time delivery by up to five ticks at fixed replay freshness would add approximately 1.96 direct early points on syn_10 and 3.72 on syn_07. This arithmetic ignores route conflicts. It suggests prioritizing missed deliveries over minor early-bonus tuning.

## 8. M1 copy-ready summary

> On 17 fixed maps, we scored 641.76 on the public suite, 569.69 on our synthetic suite and 536.46 on adversarial stress tests. We recorded no crashes, restricted-zone violations or invalid actions. Our newer controller gained 6.94 synthetic points overall, but the weakest map fell by 5.60. In a separate 20-map validation pool, the weighted score improved by 10.50. Relay deliveries during blackouts remain a challenge. These are local results and the hidden competition maps are unknown.

No supplied single-heuristic variant was evaluated. Avoid attributing the gain to one change or claiming an algorithm was rejected without evidence. The recommendation is to review the worst case before selecting the submission.

## 9. M4 copy-ready handoff

Use `$E/base_relay.json` and `$E/candidate_relay.json` in Viewer v2 Compare Mode. On seed 1010, starter drones crash at 52, 53 and 54. The current controller has no crashes. Show the offline wait at 74–115 and D02_R revealing 12 jobs at 144. The score goes from 60.37 to 478.49. On seed 5002 in `$E/adv_02_nfz_corridor_wall.json`, D01_H clears the line to O091 past NFZ-3 at tick 108 and delivers on time at 117. The separate pad famine replay confirms 190 drone-ticks waiting for charging.

The API `tools.stress_gen.build_scenario(scen_id, name, biome, seed, **options)` remains compatible with M4. The isolated sweep uses `python tools/sweep.py --bot submissions/team_bot.py --seeds 15 --base-seed 630000 --out "$E/sweep_new"`. Use a new output directory for a fresh run. Avoid exposing the reserved 910001–910010 seeds to iterative tuning.

## 10. Verification record

PASS on 29 tests, official AST, determinism, timing, byte identity, fingerprint matching, all 17 repeated non-timing results, 100 exact cache hits, 13 isolated scenarios over 240 ticks, Python compilation, Python 3.9 grammar and skill parity. The current public runner and harness both returned 686.33, 671.93, 682.17 and 599.33 in map order. The starter matched too. Current fixed-suite peak initial CPU was 15.62 ms, decision CPU 843.75 ms and tick wall 16.468 ms. A separate live repeat peaked at 23.565 ms wall time. No final tests failed or were blocked.

The initial direct test invocation failed on the root import and the module form passed. An intermediate timeout test caught missing-data aggregation, corrected before the final tests. A repeat pilot refused to overwrite an earlier layout after the generator changed. A fresh varied-layout directory resolved that conflict. The local command ledger below includes exit codes. It records verification runs, including the initial failed direct test and protected pilot rerun. Commands with identical output locations document history. Choose new output tags for new evidence.

## 11. Release readiness

- M2 infrastructure **COMPLETE**. Official controller and package verification **PASS**. Current controller scored higher than the fallback on all three fixed suite Finals. Algorithm selection and competition submission **NOT RUN** by M2.
- Team code `DD-2026-E1056459`, confirmed in the team guide. Exact local source `submissions/team_bot.py`, destination `dist/DD-2026-E1056459.py`, 29,719 bytes each. Both SHA-256 values are `7bd88112c118b5d1b16d69b2166f94109e0dca4d6770b0651f30eb91e661d9f9`. Official packaged check exit 0. No other files belong in the Python submission.
- The previous verified local package is backed up in `$E/fallback/DD-2026-E1056459.py`. Its SHA-256 is `e903f4bede96e6c2f28327b538720021b03abc78901495d2c5e8bd707c95b5e5`. Starter SHA-256 is `6449cb6ccfba4baf2a1d229ec15d00da1dc31168e1f53176b42a0e824bf91a91`.
- No upload, video delivery or portal receipt was attempted. If M3 changes the file, these checks apply only to the recorded bytes.

## 12. Git safety

The original verification finished with all M2 edits local and unstaged. The team subsequently authorized publishing the M2 tools, tests and report. The shared-checkout fast-forward was independent of this work. M2 left the official files, controller, M4 assets and fixed map files untouched. Competition submission remains separate.

### Command ledger

Exit code appears before each command. The intermediate timeout test failed with exit 1 and passed after the fix. The direct test command also ran again after the import fix.

```text
1  python scripts/test_m2.py
0  python -m unittest scripts.test_m2
0  python run.py --bot bot.py --check --all
0  python tools/bench.py --bot bot.py --suite all --tag m2_before_starter
0  python tools/bench.py --bot submissions/team_bot.py --suite all --tag m2_before_team
0  python scripts/test_m2.py
0  python scripts/sync_skills.py --check
0  python run.py --bot bot.py --check --all
0  python run.py --bot submissions/team_bot.py --check --all
0  python tools/bench.py --bot bot.py --suite all --tag m2_verified_starter
0  python tools/bench.py --bot submissions/team_bot.py --suite all --tag m2_verified_team
0  python tools/sweep.py --bot submissions/team_bot.py --seeds 15 --base-seed 630000 --out $E/sweep
0  python tools/pack.py --team-code DD-2026-E1056459 --verify
0  python scripts/virtual_leaderboard.py --pool development --work $E/pool --out $E/development
0  python scripts/virtual_leaderboard.py --pool validation --work $E/pool --out $E/validation
0  python scripts/mutation_test.py --work $E/pool --out $E/mutations.json
0  python run.py --bot bot.py --scenario synthetic_scenarios/synthetic/syn_10_relay_outages.json --save-replay $E/base_relay.json --no-snapshots
0  python run.py --bot submissions/team_bot.py --scenario synthetic_scenarios/synthetic/syn_10_relay_outages.json --save-replay $E/candidate_relay.json --no-snapshots
0  python scripts/virtual_leaderboard.py --pool development --work $E/pool --out $E/development_repeat
1  python scripts/virtual_leaderboard.py --pool validation --work $E/pool --out $E/validation_repeat
0  python scripts/sync_skills.py --check
0  python run.py --bot $E/snapshot/team_bot.py --check --all
0  python tools/bench.py --bot $E/snapshot/team_bot.py --suite all --tag m2_46cd17b
0  python scripts/virtual_leaderboard.py --pool development --candidate $E/snapshot/team_bot.py --work $E/varied --out $E/varied/development_scores
0  python scripts/virtual_leaderboard.py --pool validation --candidate $E/snapshot/team_bot.py --work $E/varied --out $E/varied/validation_scores
0  python tools/sweep.py --bot $E/snapshot/team_bot.py --seeds 15 --base-seed 630000 --out $E/sweep_new
0  python tools/pack.py --bot $E/snapshot/team_bot.py --output-dir $E/verified --team-code DD-2026-E1056459 --verify
0  python scripts/score_diagnostics.py runs/latest_m2_46cd17b.json --out $E/diagnostics.json
0  python scripts/worst_map_analyzer.py runs/latest_m2_46cd17b.json --out $E/sensitivity.json
0  python scripts/failure_analyzer.py $E/base_relay.json --out $E/base_incidents.json
0  python scripts/failure_analyzer.py $E/candidate_relay.json --out $E/candidate_incidents.json
0  python scripts/compare_bots.py --base runs/latest_m2_verified_starter.json --candidate runs/latest_m2_46cd17b.json --verify $E/snapshot/team_bot.py --development $E/varied/development_scores --validation $E/varied/validation_scores --out $E/comparison.json
0  python scripts/compare_bots.py --base runs/latest_m2_verified_team.json --candidate runs/latest_m2_46cd17b.json --out $E/revision.json
0  python scripts/virtual_leaderboard.py --pool development --candidate $E/snapshot/team_bot.py --work $E/varied --out $E/varied/development_scores_repeat
0  python scripts/virtual_leaderboard.py --pool validation --candidate $E/snapshot/team_bot.py --work $E/varied --out $E/varied/validation_scores_repeat
0  python scripts/virtual_leaderboard.py --pool validation --base $E/fallback/DD-2026-E1056459.py --candidate $E/snapshot/team_bot.py --work $E/varied --out $E/varied/revisions
0  python scripts/experiment_runner.py --bot $E/fallback/DD-2026-E1056459.py --bot $E/snapshot/team_bot.py --fixed runs/latest_m2_verified_team.json --fixed runs/latest_m2_46cd17b.json --work $E/varied --out $E/experiments
0  python tools/stress_gen.py --seed 13000 --output-dir $E/generated
0  python tools/stress_gen.py --seed 13000 --output-dir $E/generated --validate-only
0  python tools/stress_gen.py --validate-only
0  python tools/bench.py --bot submissions/team_bot.py --suite all --tag m2_final_repeat --output-dir $E/repeat
0  python run.py --bot submissions/team_bot.py --check --all
0  if (((Get-FileHash submissions/team_bot.py).Hash -ne (Get-FileHash $E/verified/DD-2026-E1056459.py).Hash) -or ((Get-FileHash dist/DD-2026-E1056459.py).Hash -ne (Get-FileHash $E/fallback/DD-2026-E1056459.py).Hash)) {throw 'Source or previous package changed'}; python tools/pack.py --team-code DD-2026-E1056459 --verify --replace
0  python run.py --bot $E/snapshot/team_bot.py --scenario synthetic_scenarios/adversarial/adv_02_nfz_corridor_wall.json --no-snapshots --save-replay $E/adv_02_nfz_corridor_wall.json
0  python run.py --bot $E/snapshot/team_bot.py --scenario synthetic_scenarios/synthetic/syn_07_cold_chain_blitz.json --no-snapshots --save-replay $E/syn_07_cold_chain_blitz.json
0  python run.py --bot $E/snapshot/team_bot.py --scenario synthetic_scenarios/synthetic/syn_03_pad_famine.json --no-snapshots --save-replay $E/syn_03_pad_famine.json
0  python scripts/dispatch_audit.py synthetic_scenarios/adversarial/adv_02_nfz_corridor_wall.json $E/adv_02_nfz_corridor_wall.json --out $E/audit_adv_02_nfz_corridor_wall.json
0  python scripts/dispatch_audit.py synthetic_scenarios/synthetic/syn_07_cold_chain_blitz.json $E/syn_07_cold_chain_blitz.json --out $E/audit_syn_07_cold_chain_blitz.json
0  python scripts/dispatch_audit.py synthetic_scenarios/synthetic/syn_03_pad_famine.json $E/syn_03_pad_famine.json --out $E/audit_syn_03_pad_famine.json
0  python scripts/dispatch_audit.py synthetic_scenarios/synthetic/syn_10_relay_outages.json $E/candidate_relay.json --out $E/audit_syn_10_relay_outages.json
0  python scripts/failure_analyzer.py $E/adv_02_nfz_corridor_wall.json --out $E/wall_incidents.json
0  python scripts/failure_analyzer.py $E/base_relay.json --out $E/base_review.json
0  python scripts/failure_analyzer.py $E/candidate_relay.json --out $E/candidate_review.json
0  $env:PYTHONPYCACHEPREFIX='$E/bytecode'; python -m py_compile tools/stress_gen.py tools/bench.py tools/pack.py (Get-ChildItem scripts/*.py).FullName
0  python scripts/test_m2.py
0  python scripts/test_m2_final.py -v
0  python scripts/m2_report.py runs/latest_m2_46cd17b.json --work $E --out $E/final_handoff.json
0  python scripts/compare_bots.py --base runs/latest_m2_verified_starter.json --candidate runs/latest_m2_verified_starter.json --verify bot.py --out $E/starter_check.json
0  python tools/pack.py --team-code DD-2026-E1056459 --verify
```
