"""Regression checks for the saved M4 evidence and the QA tools."""
import json
import unittest
from pathlib import Path

from runs.qa_drill import drill
from tools import sweep, visualize

RUNS = Path(__file__).resolve().parent


def read(name):
    return json.loads((RUNS / name).read_bytes())


class SweepTests(unittest.TestCase):
    def test_changing_block_reasons_and_gaps(self):
        frames = []
        for tick, status in enumerate(["WAITING_PAD", "NO_POWER", "DOCKED", "CHARGING",
                                       "DOCKED", "WAITING_PAD"]):
            frames.append(dict(tick=tick, hubs=[dict(id="H", power_status=(
                "OUTAGE" if tick in (1, 2) else "ONLINE"))],
                drones=[dict(id="D", x=0, y=0, battery=20, max_battery=100, status=status)]))
        spells = sweep.blocked_spells(dict(hubs=[dict(id="H", x=0, y=0)], frames=frames))
        self.assertEqual([(s["start"], s["status"]) for s in spells],
                         [(0, "WAITING_PAD"), (1, "NO_POWER"), (2, "OUTAGE_STANDBY"),
                          (5, "WAITING_PAD")])
        self.assertEqual(sweep.longest_block(spells), 3)

    def test_failure_counts_as_zero(self):
        result = sweep.summarize([
            dict(score=100, error="", seed=1, scenario="a"),
            dict(score=0, error="Tick timeout", seed=2, scenario="b")])
        self.assertEqual((result["errors"], result["worst_seed"], result["final_score"]), (1, 2, 35))

    def test_rebuild_summary_and_worst_map(self):
        for folder in ("qa/", "qa/baseline/"):
            report = read(folder + "sweep.json")
            rows = report["results"]
            self.assertEqual([r["seed"] for r in rows], list(range(620000, 620030)))
            self.assertEqual(sweep.summarize(rows), report["summary"])
            for n in (15, 25):
                self.assertEqual(sweep.summarize(rows[:n]), report["prefixes"][str(n)])
            self.assertEqual(sweep.make_unseen(report["summary"]["worst_seed"]),
                             read(folder + "worst_scenario.json"))

    def test_chart_rejects_mismatched_suites(self):
        series = read("qa/comparison.json")
        series["Baseline"]["public"].popitem()
        with self.assertRaisesRegex(ValueError, "different public maps"):
            visualize.compare(series)


class ReplayTests(unittest.TestCase):
    def test_comparisons_match_scores_and_timeline(self):
        series = read("qa/comparison.json")
        scores = {}
        for slot, name, folder in (("base", "Baseline", "qa/baseline/"),
                                   ("final", list(series)[-1], "qa/")):
            rows = read(folder + "sweep.json")["results"]
            scores[slot] = {r["scenario"]: r["score"] for r in rows}
            scores[slot].update(series[name]["public"])
        for tag in ("pub03", "pub04", "frontier", "worst", "recovery", "diversion"):
            with self.subTest(tag=tag):
                base = read(f"base_{tag}.json")
                team = read(f"final_{tag}.json")
                for key in ("seed", "scenario_id", "hubs", "max_ticks", "engine_version"):
                    self.assertEqual(base[key], team[key])
                for slot, replay in (("base", base), ("final", team)):
                    self.assertEqual([f["tick"] for f in replay["frames"]], list(range(240)))
                    self.assertEqual(replay["final_score"]["total_score"],
                                     scores[slot][replay["scenario_id"]])
                    self.assertIn(replay["team_name"], ("bot", "team_bot"))

    def test_drill_and_delayed_reassignment(self):
        fixture = read("qa/engine_drill.json")
        self.assertEqual(fixture["team_name"], "Scripted QA drill")
        expected = [dict(tick=16, order="O087", sender="D01_H", receiver="D02_R", hub="J")]
        self.assertEqual(sweep.handoffs(fixture), expected)
        self.assertEqual(sweep.handoffs(drill()), expected)
        delayed = read("final_recovery.json")
        self.assertFalse(sweep.handoffs(delayed))
        self.assertTrue(any(e["type"] == "UNLOAD" and "HO001" in e["order_ids"]
                            for e in delayed["events"]))
        self.assertTrue(any(e.get("order_id") == "HO001" and e["drone_id"] == "D02_R"
                            and e["type"] == "DELIVERY" for e in delayed["events"]))


if __name__ == "__main__":
    unittest.main()
