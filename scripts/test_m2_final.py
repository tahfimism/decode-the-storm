"""Executable M2 integration and negative-path regression checks."""
import copy
import csv
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_bots
import dispatch_audit
import failure_analyzer
import mutation_test
import score_diagnostics
import virtual_leaderboard as vl
from m2_common import ROOT, bench, final, matched, read
from tools import pack, stress_gen
from worst_map_analyzer import sensitivity


class Isolated(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.bot = self.root / "controller.py"
        self.bot.write_bytes((ROOT / "bot.py").read_bytes())
        self.items = bench.list_suite_paths("public")[:1]


class Generation(Isolated):
    def test_seed_and_preservation(self):
        out = self.root / "synthetic"
        out.mkdir()
        extra = out / "unrelated.json"
        extra.write_bytes(b"owned by someone else")
        first = stress_gen.generate(self.root, 123)
        self.assertEqual(first, stress_gen.generate(self.root, 123, True))
        self.assertNotEqual(first, stress_gen.generate(self.root, 124))
        self.assertEqual(extra.read_bytes(), b"owned by someone else")
        with self.assertRaises(ValueError):
            stress_gen.generate(self.root, 123, True)

    def test_malformed_fields(self):
        sc = stress_gen.make_synthetic_suite()[9]
        for key, field, value in (
            ("hubs", "charge_pads", 0), ("hubs", "x", float("nan")),
            ("orders", "weight", 17), ("orders", "hub_id", "missing"),
            ("orders", "deadline_tick", -1), ("orders", "id", sc["orders"][1]["id"]),
            ("hidden_orders", "recon_zone_id", "missing"), ("hidden_orders", "rel_expire", 0),
            ("default_fleet", "home_hub", "missing"), ("recon_zones", "active_tick", 240),
            ("hub_blackouts", "warn_tick", 240), ("no_fly_zones", "end_tick", 240),
            ("orders", "decay_rate", -1), ("wind_schedule", "vx", float("inf"))):
            bad = copy.deepcopy(sc)
            bad[key][0][field] = value
            with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                stress_gen.validate(bad)
        sc["storms"][0]["surges"][0]["start_tick"] = 300
        with self.assertRaises(ValueError):
            stress_gen.validate(sc)

    def test_m4_compatibility(self):
        from tools.sweep import make_unseen
        for seed in range(6):
            sc = make_unseen(620000+seed)
            self.assertEqual(stress_gen.validate(sc)["validation"], "PASS")

    def test_pools_are_disjoint_and_layouts_change(self):
        pools = vl.generate_pool(self.root)
        seeds = set()
        layouts = set()
        for name, pool in pools.items():
            for m in pool["maps"]:
                seeds.add(m["seed"])
                scenario = read(self.root / name / (m["scenario"] + ".json"))
                layouts.add(tuple((h["x"], h["y"]) for h in scenario["hubs"]))
        self.assertEqual(len(seeds), 60)
        self.assertEqual(len(layouts), 60)
        self.assertFalse((self.root / "holdout.used").exists())

    def test_mutation_isolation(self):
        sc = mutation_test.original(1234)
        original = copy.deepcopy(sc)
        tests = list(mutation_test.variants(sc))
        self.assertEqual(len(tests), 10)
        for name, variant, keys in tests:
            self.assertEqual(len(keys), 2 if name in ("budget", "cargo", "decay", "deadlines") else 1)
            self.assertEqual(sc["seed"], variant["seed"])
            stress_gen.validate(variant)
        self.assertEqual(sc, original)


class Harness(Isolated):
    def test_aggregate(self):
        for scores, result in (([900]*3 + [100], 520), ([750]*4, 750),
                               ([1000, 1010, 1020, 1030], 1010.5)):
            self.assertEqual(final(scores), result)

    def test_security_and_bad_maps(self):
        self.bot.write_bytes(b"import os")
        with self.assertRaises(ValueError):
            bench.evaluate(self.bot, self.items, "bad")
        self.bot.write_bytes((ROOT / "bot.py").read_bytes())
        bad = self.root / "bad.json"
        bad.write_bytes(b"{")
        with self.assertRaises(ValueError):
            bench.evaluate(self.bot, [("public", bad)], "bad")
        with self.assertRaises(ValueError):
            bench.evaluate(self.bot, self.items*2, "bad")
        with patch.object(bench, "ROOT", self.root):
            with self.assertRaises(ValueError):
                bench.list_suite_paths("adversarial", complete=True)

    def test_controller_failures_zero(self):
        for body in ("def decide(self,state): return ()", "def decide(self,state): return 1/0",
                     "def select_fleet(self,config): return [{}]"):
            self.bot.write_text("class SkyFleetController:\n def __init__(self,config): pass\n "+body,
                                encoding="utf-8")
            result = bench.evaluate(self.bot, self.items, "failure", self.root / "cache")
            row = result["results"][0]
            self.assertEqual(row["failure_type"], "controller")
            self.assertEqual(row["total_score"], 0)
            self.assertIsNone(row.get("delivered"))
            self.assertFalse((self.root / "cache").exists())

    def test_snapshot_cache_export(self):
        simulate = bench.run_map
        original = self.bot.read_bytes()
        def change(snapshot, path, tag):
            self.bot.write_bytes(original + b"\n# changed")
            self.assertEqual(snapshot.read_bytes(), original)
            return simulate(snapshot, path, tag)
        cache = self.root / "cache"
        with patch.object(bench, "run_map", side_effect=change):
            report = bench.evaluate(self.bot, self.items, "fixed", cache)
        self.assertEqual(bench.digest(original), report["controller_sha256"])
        self.assertEqual(bench.evaluate(self.bot, self.items, "fixed", cache)["cache_hits"], 0)
        self.bot.write_bytes(original)
        again = bench.evaluate(self.bot, self.items, "fixed", cache)
        self.assertEqual(again["cache_hits"], 1)
        self.assertEqual(again["results"], report["results"])
        bench.save(report, self.root)
        bench.save(again, self.root)
        self.assertEqual(len(list(self.root.glob("latest_fixed_*.json"))), 1)
        with (self.root / "latest_fixed.csv").open(encoding="utf-8") as f:
            self.assertEqual(float(next(csv.DictReader(f))["total_score"]), report["summary"]["public"]["final"])
        path = self.root / self.items[0][1].name
        path.write_bytes(self.items[0][1].read_bytes()+b"\n")
        changed = bench.evaluate(self.bot, [("public", path)], "fixed", cache)
        self.assertEqual(changed["cache_hits"], 0)
        with self.assertRaises(ValueError):
            matched(report, changed)
        again["engine_fingerprint"] = "unrelated"
        with self.assertRaises(ValueError):
            matched(report, again)

    def test_unsafe_tag(self):
        with patch.object(sys, "argv", ["bench", "--tag", "../wrong"]), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            bench.main()


class Analysis(unittest.TestCase):
    def test_coverage_and_safety(self):
        metrics = score_diagnostics.losses(dict(delivered=3, total_orders=11, crashes=4, nfz=9, invalid=18))
        self.assertEqual(metrics["full_coverage_count"], 4)
        self.assertEqual(metrics["remaining"], 1)
        self.assertEqual(metrics["safety_loss"], 125)
        self.assertAlmostEqual(metrics["coverage_factor"], 3/3.3)
        self.assertIsNone(metrics["work"])
        self.assertIsNone(score_diagnostics.losses({})["safety_loss"])
        self.assertEqual(score_diagnostics.losses(dict(delivered=0))["safety_loss"], 125)

    def test_switch_ties_and_limits(self):
        for scores in ([0, 0, 30], [400, 400, 400], [1055], [1000, 1010, 1020]):
            rows = [dict(scenario=str(i), total_score=s) for i, s in enumerate(scores)]
            data = sensitivity(rows)
            self.assertEqual(len(data["minimum"]), scores.count(min(scores)))
            self.assertEqual([r["total_score"] for r in rows], list(scores))
            for row in data["ranked"]:
                i = int(row["scenario"])
                for step, result in row["gains"].items():
                    expected = list(scores)
                    expected[i] = min(1060, expected[i]+int(step))
                    self.assertEqual(result["final"], final(expected))
        with self.assertRaises(ValueError):
            sensitivity([dict(scenario="bad", total_score=1061)])

    def test_sampling_and_bootstrap(self):
        kinds = list(range(10))*3
        sets = vl.sample_sets(kinds, 1000, 9)
        self.assertTrue(all(len({kinds[i] for i in group}) == 7 for group in sets))
        self.assertEqual(sets, vl.sample_sets(kinds, 1000, 9))
        self.assertEqual(vl.percentile([1, 5, 9], 25), 3)
        self.assertEqual(vl.bootstrap([4, -1, 2], 15), vl.bootstrap([4, -1, 2], 15))

    def test_identical_pairs_and_provenance(self):
        rows = [dict(scenario=str(i), total_score=i, suite="validation", scenario_hash=str(i),
                     error="", archetype=str(i)) for i in range(10)]
        a = dict(controller_sha256="a", engine_fingerprint="x", benchmark_version="v", sandboxed=True,
                 limits_ms=[], suite_fingerprint=bench.suite_hash(rows), results=rows)
        b = dict(a, results=rows[::-1])
        result = vl.simulate(a, b, rows, count=50)
        self.assertEqual(result["paired"]["tie"], 1)
        self.assertEqual(result["paired"]["scenario_mean_delta_ci95"], [0, 0])
        self.assertEqual(compare_bots.compare(a, b)["recommendation"], "REVIEW")
        with self.assertRaises(ValueError):
            matched(a, dict(b, benchmark_version="different"))

    def test_replay_intervals(self):
        replay = read(ROOT / "runs/base_frontier.json")
        before = bench.fingerprint(replay)
        report = failure_analyzer.analyze(replay)
        self.assertEqual(bench.fingerprint(replay), before)
        self.assertEqual(sum(e["end"]-e["start"]+1 for e in report["incidents"] if e["kind"]=="nfz"),
                         replay["final_score"]["stats"]["nfz_violations"])

    def test_dispatch_audit_uses_actual_events(self):
        replay = read(ROOT / "runs/final_pub04.json")
        scenario = read(ROOT / "scenarios" / (replay["scenario_id"] + ".json"))
        audit = dispatch_audit.audit(scenario, replay)
        delivered = {e["order_id"] for e in replay["events"] if e["type"] == "DELIVERY"}
        self.assertTrue(all(r["order"] not in delivered for r in audit["opportunities"]))
        self.assertTrue(all(r["order"] in delivered for r in audit["bonus_top_five"]))
        scenario["seed"] += 1
        with self.assertRaises(ValueError):
            dispatch_audit.audit(scenario, replay)


class Packaging(Isolated):
    def run_pack(self, code, *extra):
        args = ["pack", "--team-code", code, "--bot", str(self.bot), "--output-dir", str(self.root), *extra]
        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return pack.main()

    def test_bad_inputs(self):
        for code in ("", "TEAM_CODE", "YOUR_TEAM_CODE", "NUL", "../file", "a/b"):
            self.assertNotEqual(self.run_pack(code), 0)
        for data in (b"\xff", b"pass", b"import os", b"class SkyFleetController: pass"):
            self.bot.write_bytes(data)
            self.assertNotEqual(self.run_pack("TEST-1"), 0)
        self.bot = self.root / "absent.py"
        self.assertNotEqual(self.run_pack("TEST-1"), 0)

    def test_exit_code_and_prior_bytes(self):
        path = self.root / "TEST-2.py"
        path.write_bytes(b"earlier")
        self.assertEqual(self.run_pack("TEST-2"), 1)
        with patch.object(pack.subprocess, "run") as proc:
            proc.return_value.returncode = 17
            self.assertEqual(self.run_pack("TEST-2", "--verify", "--replace"), 17)
        self.assertEqual(path.read_bytes(), b"earlier")

    def test_actual_verification(self):
        self.assertEqual(self.run_pack("TEST-3", "--verify"), 0)
        self.assertEqual((self.root / "TEST-3.py").read_bytes(), self.bot.read_bytes())


if __name__ == "__main__":
    unittest.main()
