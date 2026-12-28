"""Run with python -m unittest scripts.test_m2 from the repository root."""

import io
import json
import math
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from skyfleet.engine import SimulationEngine
from skyfleet.validator import validate_fleet_draft
from tools import bench, pack, stress_gen


class ScenarioTests(unittest.TestCase):
    def test_seeded_suites(self):
        for seed in (1000, 12345):
            synthetic = stress_gen.make_synthetic_suite(seed)
            adversarial = stress_gen.make_adversarial_suite(seed + 4000)
            self.assertEqual(synthetic, stress_gen.make_synthetic_suite(seed))
            self.assertEqual(adversarial, stress_gen.make_adversarial_suite(seed + 4000))
            self.assertGreaterEqual(len(synthetic), 7)
            self.assertGreaterEqual(len(synthetic) + len(adversarial), 10)
            for scenario in synthetic + adversarial:
                with self.subTest(seed=seed, scenario=scenario["id"]):
                    engine = SimulationEngine(scenario, record_replay=False)
                    cfg = engine.get_init_config()
                    hubs = {h["id"] for h in cfg["hubs"]}
                    _, errors = validate_fleet_draft(
                        cfg["default_fleet"], cfg["fleet_budget"], cfg["max_fleet_size"], hubs
                    )
                    self.assertEqual(errors, [])
                    self.assertTrue(680 <= cfg["fleet_budget"] <= 1000)
                    self.assertIn(len(engine.storms), (2, 3))
                    self.assertTrue(all(s["surges"] for s in engine.storms))
                    orders = scenario["orders"] + scenario["hidden_orders"]
                    self.assertTrue(145 <= len(orders) <= 205)
                    self.assertEqual(len({o["id"] for o in orders}), len(orders))
                    self.assertTrue(all(o["origin_hub_id"] in hubs for o in orders))
                    self.assertEqual(sum(z["hidden_order_count"] for z in cfg["initial_recon_zones"]),
                                     len(scenario["hidden_orders"]))
                    self.assertEqual(engine.get_score(as_of_tick=239)["stats"]["spawned_orders"], len(orders))

    def test_stress_patterns(self):
        maps = {s["id"]: s for s in stress_gen.make_synthetic_suite() + stress_gen.make_adversarial_suite()}
        cargo = maps["syn_02_heavy_cargo"]["orders"]
        for start in (25, 90, 155):
            burst = [o for o in cargo if start <= o["spawn_tick"] <= start + 4 and o["weight"] > 7.5]
            self.assertGreaterEqual(len(burst), 8)
        zones = maps["adv_02_nfz_corridor_wall"]["no_fly_zones"]
        self.assertLess(max(z["start_tick"] for z in zones), min(z["end_tick"] for z in zones))
        for a, b in zip(zones, zones[1:]):
            self.assertLess(math.hypot(a["x"] - b["x"], a["y"] - b["y"]), a["radius"] + b["radius"])
        a, b = maps["syn_08_hidden_recon_surge"]["recon_zones"]
        self.assertGreater(math.hypot(a["x"] - b["x"], a["y"] - b["y"]), 320)
        self.assertGreater(min(a["active_tick"], b["active_tick"]), 100)

    def test_tight_budget_layouts(self):
        maps = {s["id"]: s for s in stress_gen.make_synthetic_suite()}
        depots = maps["syn_09_isolated_depots"]
        self.assertEqual(depots["recon_zones"], [])
        self.assertEqual(depots["hidden_orders"], [])
        self.assertTrue(all(h["charge_pads"] == 1 for h in depots["hubs"]))
        relay = maps["syn_10_relay_outages"]
        self.assertLessEqual(relay["fleet_budget"], 750)
        engine = SimulationEngine(relay, record_replay=False)
        for _ in range(70):
            engine.step([])
        hubs = engine.get_observation()["hubs"]
        self.assertEqual(sum(h["power_status"] == "OUTAGE" for h in hubs), 2)
        center = hubs[0]
        origins = {h["id"]: h for h in hubs}
        # Light consignments from a spoke to the opposite side of the relay.
        def crosses_center(order):
            origin = origins[order["hub_id"]]
            return (order["weight"] <= 5 and origin != center and
                    all(abs(order[k] + origin[k] - 2 * center[k]) <= 75 for k in ("x", "y")))

        self.assertGreater(sum(map(crosses_center, relay["orders"])), 40)


class HarnessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.bot = self.root / "example.py"
        self.bot.write_bytes((bench.ROOT / "bot.py").read_bytes())

    def run_tool(self, tool, *args):
        with patch.object(tool, "ROOT", self.root), patch.object(sys, "argv", ["tool", "--bot", str(self.bot), *args]):
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                return tool.main()

    def test_incomplete_suite(self):
        with patch.object(bench, "ROOT", self.root):
            with self.assertRaises(ValueError):
                bench.list_suite_paths("synthetic")

    def test_all_requires_ten_combined_proxy_maps(self):
        for directory, count in (("scenarios", 4), ("synthetic_scenarios/synthetic", 7),
                                 ("synthetic_scenarios/adversarial", 2)):
            folder = self.root / directory
            folder.mkdir(parents=True)
            for i in range(count):
                (folder / f"{i}.json").touch()
        with patch.object(bench, "ROOT", self.root):
            self.assertEqual(len(bench.list_suite_paths("synthetic")), 7)
            with self.assertRaisesRegex(ValueError, "at least 10"):
                bench.list_suite_paths("all")

    def test_stalled_decision_is_terminated_and_next_map_runs(self):
        self.bot.write_text(
            "class SkyFleetController:\n"
            "    def __init__(self, config):\n"
            "        self.stall = len(config['hubs']) == 3\n"
            "    def decide(self, state):\n"
            "        while self.stall:\n"
            "            pass\n"
            "        return []\n", encoding="utf-8"
        )
        paths = bench.list_suite_paths("public")[:2]
        with patch.object(bench, "list_suite_paths", return_value=paths):
            self.assertEqual(self.run_tool(bench), 1)
        report = json.loads((self.root / "runs/latest_example.json").read_text(encoding="utf-8"))
        first, second = report["results"]
        self.assertIn("TickTimeout", first["error"])
        self.assertGreater(first["max_wall_ms"], bench.official_run.MAX_TICK_WALL_MS)
        self.assertEqual(first["total_score"], 0)
        self.assertFalse(second["error"])
        self.assertGreater(second["total_orders"], 0)

    def test_timeout_counts_as_zero_and_remaining_maps_run(self):
        paths = bench.list_suite_paths("public")[:2]
        simulate = bench.run_map

        def timed_run(snapshot, path, tag):
            result = simulate(snapshot, path, tag)
            if path == paths[0][1]:
                result["cpu_total_ms"] = bench.official_run.MAX_TOTAL_CPU_MS + 1
            return result

        with patch.object(bench, "list_suite_paths", return_value=paths), \
                patch.object(bench, "run_map", side_effect=timed_run):
            self.assertEqual(self.run_tool(bench), 1)
        report = json.loads((self.root / "runs/latest_example.json").read_text(encoding="utf-8"))
        first, second = report["results"]
        self.assertEqual(first["total_score"], 0)
        self.assertIn("cpu_total_ms", first["error"])
        self.assertGreater(second["total_score"], 0)
        self.assertEqual(report["summary"]["public"]["final"], round(0.70 * (second["total_score"] / 2), 2))

    def test_reject_disallowed_import_before_loading_or_packaging(self):
        self.bot.write_text("import os\n", encoding="utf-8")
        with patch.object(bench, "list_suite_paths", return_value=bench.list_suite_paths("public")), \
                patch.object(bench, "run_map") as load:
            self.assertEqual(self.run_tool(bench), 1)
            load.assert_not_called()
        self.assertEqual(self.run_tool(pack), 1)
        self.assertFalse((self.root / "dist/TEAM_CODE.py").exists())

    def test_incomplete_public_suite_cannot_verify_package(self):
        (self.root / "scenarios").mkdir()
        for i in range(3):
            (self.root / "scenarios" / f"{i}.json").touch()
        with patch.object(pack.subprocess, "run") as verify:
            self.assertEqual(self.run_tool(pack, "--verify"), 1)
            verify.assert_not_called()
        self.assertFalse((self.root / "dist/TEAM_CODE.py").exists())

    def test_failed_verification_preserves_previous_package(self):
        self.assertEqual(self.run_tool(pack, "--team-code", "TEST-1"), 0)
        package = self.root / "dist/TEST-1.py"
        original = self.bot.read_bytes()
        self.bot.write_bytes(original + b"\n# changed\n")
        with patch.object(pack, "public_maps"), patch.object(pack.subprocess, "run") as verify:
            verify.return_value.returncode = 1
            self.assertEqual(self.run_tool(pack, "--team-code", "TEST-1", "--verify", "--replace"), 1)
            self.assertEqual(verify.call_args.args[0][-4:], ["--bot", str(package), "--check", "--all"])
        self.assertEqual(package.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
