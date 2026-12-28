"""Refresh paired Viewer v2 artifacts from the public and saved holdout suites."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
sys.path.insert(0, str(ROOT))
from tools.sweep import make_unseen


def export_pair(tag, scenario):
    identity = json.loads(scenario.read_text(encoding="utf-8-sig"))
    with tempfile.TemporaryDirectory() as tmp:
        outputs = []
        for slot, source in (("base", "bot.py"), ("final", "submissions/team_bot.py")):
            path = Path(tmp) / f"{slot}_{tag}.json"
            subprocess.run(
                [sys.executable, "run.py", "--bot", source, "--scenario", str(scenario),
                 "--save-replay", str(path), "--no-snapshots"],
                cwd=ROOT, timeout=90, check=True, stdout=subprocess.DEVNULL,
            )
            replay = json.loads(path.read_bytes())
            if (replay["scenario_id"] != identity["id"] or replay["seed"] != identity["seed"]
                    or [f["tick"] for f in replay["frames"]] != list(range(identity["max_ticks"]))):
                raise ValueError(f"Incomplete or mismatched replay {path.name}")
            print(path.name, replay["final_score"]["total_score"])
            outputs.append(path)
        for path in outputs:
            (RUNS / path.name).write_bytes(path.read_bytes())


if __name__ == "__main__":
    for key in ("03", "04"):
        export_pair("pub" + key, next((ROOT / "scenarios").glob(f"pub_{key}_*.json")))
    export_pair("worst", RUNS / "qa/worst_scenario.json")
    export_pair("frontier", RUNS / "qa/baseline/worst_scenario.json")
    with tempfile.TemporaryDirectory() as tmp:
        for seed, tag in ((620000, "recovery"), (620011, "diversion")):
            path = Path(tmp) / f"{tag}.json"
            path.write_text(json.dumps(make_unseen(seed)), encoding="utf-8")
            export_pair(tag, path)
