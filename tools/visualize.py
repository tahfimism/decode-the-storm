#!/usr/bin/env python3
"""Render a 1920x1080 controller comparison from matched benchmark suites.

Use tools/bench.py --suite all with tags baseline, v1 (optional) and team_bot.
Use --final final to select an explicitly tagged final run. Requires Pillow.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from skyfleet.scoring import aggregate_round_scores

RUNS = ROOT / "runs"
SNAPSHOT = RUNS / "qa" / "comparison.json"
SUITES = {"public": "Public", "synthetic": "Synthetic", "adversarial": "Adversarial"}
COLORS = ["#82B4F9", "#B79BFF", "#48DEC0"]
TEXT, MUTED, GOLD = "#F3F7FF", "#A6BACF", "#FFCA67"


def read_series(path):
    report = json.loads(path.read_text(encoding="utf-8"))
    scores = {key: {} for key in SUITES}
    for r in report["results"]:
        suite, scenario = r["suite"], r["scenario"]
        if r.get("error") or scenario in scores[suite] or not math.isfinite(r["total_score"]):
            raise ValueError(f"{path.name} has a failed or duplicate map or invalid score: {scenario}")
        scores[suite][scenario] = r["total_score"]
    if not all(scores.values()):
        raise ValueError(f"{path.name} is incomplete. Benchmark with --suite all.")
    return scores


def compare(series):
    baseline = series["Baseline"]
    result = {}
    for name, scores in series.items():
        result[name] = {}
        for key in SUITES:
            if scores[key].keys() != baseline[key].keys():
                raise ValueError(f"{name} and Baseline use different {key} maps. Rerun both benchmarks.")
            result[name][key] = aggregate_round_scores(list(scores[key].values()))
    return result


@lru_cache(None)
def font(size, bold=False):
    from PIL import ImageFont
    for face in (["segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"] if bold else
                 ["segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf"]):
        try:
            return ImageFont.truetype(face, size * 2)
        except OSError:
            continue
    raise OSError("Install Segoe UI, DejaVu Sans or Arial for chart text.")


def canvas():
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (3840, 2160), "#0A1424")
    draw = ImageDraw.Draw(image)

    def label(x, y, text, size=26, color=TEXT, bold=False, anchor="lm"):
        draw.text((x*2, y*2), text, fill=color, font=font(size, bold), anchor=anchor)

    def box(x, y, w, h, color, radius=0):
        draw.rounded_rectangle((x*2, y*2, (x+w)*2, (y+h)*2), radius*2, fill=color)

    def diamond(x, y):
        draw.polygon([(x*2, y*2-22), (x*2+22, y*2), (x*2, y*2+22), (x*2-22, y*2)],
                     fill=GOLD, outline="#091322", width=4)

    def save(path):
        image.resize((1920, 1080), Image.Resampling.LANCZOS).save(path)
    return label, box, diamond, save


def render(series, output):
    summary = compare(series)
    label, box, diamond, save = canvas()
    last = list(series)[-1]
    baseline = series["Baseline"]
    count = sum(len(s) for s in baseline.values())
    label(86, 70, "DECODE THE STORM     /     FLEET BENCHMARK", 23, COLORS[2], True)
    label(86, 145, "Controller scores by map set", 59, bold=True)
    label(1830, 78, f"{count} maps", 36, TEXT, True, "rm")
    label(1830, 145, "70% average  +  30% minimum", 29, MUTED, False, "rm")
    box(86, 213, 1748, 2, "#2D425A")
    label(86, 265, "MAP SET", 21, MUTED, True)
    label(420, 265, "CONTROLLER", 21, MUTED, True)
    label(1625, 265, "SCORE", 21, MUTED, True, "rm")
    diamond(1668, 265)
    label(1825, 265, "MINIMUM", 21, GOLD, True, "rm")

    left, right = 663, 1440
    largest = max(v["final_score"] for stage in summary.values() for v in stage.values())
    step = max(10, math.ceil(largest / 40) * 10)
    scale = (right-left) / (4*step)
    for tick in range(5):
        x = left + tick*step*scale
        label(x, 265, str(tick*step), 23, MUTED, False, "mm")

    for n, (key, title) in enumerate(SUITES.items()):
        top = 302 + 211*n
        box(76, top, 1768, 197, "#112239" if n % 2 == 0 else "#14283F", 16)
        label(104, top+76, title, 37, TEXT, True)
        label(105, top+126, f"{len(baseline[key])} maps", 26, MUTED)
        for tick in range(5):
            box(left+tick*step*scale, top+20, 1, 157, "#2E425C")
        middle = "V1 early" if "V1 early" in series else "V1"
        for i, name in enumerate(("Baseline", middle, last)):
            if name not in summary:
                continue
            y = top + 98 + (i-1) * (55 if middle in summary else 34)
            entry = summary[name][key]
            value, minimum = entry["final_score"], entry["min_score"]
            label(420, y, name, 27, COLORS[i], True)
            if value > 0:
                box(left, y-12, scale*value, 24, COLORS[i], 5)
            diamond(left + minimum*scale, y)
            label(1625, y, f"{value:.2f}", 29, TEXT, True, "rm")
            label(1825, y, f"{minimum:.2f}", 28, GOLD, False, "rm")
    if series[last] == baseline:
        caption = f"{last} and baseline scored identically on all {count} maps."
    else:
        delta = summary[last]["synthetic"]["final_score"] - summary["Baseline"]["synthetic"]["final_score"]
        caption = f"{last} vs baseline on synthetic maps    {delta:+.2f} points"
    label(86, 993, caption, 28, TEXT, True)
    label(1832, 993, "Local tests   /   Engine 2.1.0", 24, MUTED, False, "rm")
    save(output)


def render_holdout(report, output):
    label, box, diamond, save = canvas()
    rows = sorted(report["results"], key=lambda r: (r["score"], r["seed"]))
    if not rows or any(row["error"] for row in rows):
        raise ValueError("Resolve sweep errors before using the chart for video.")
    agg = aggregate_round_scores([row["score"] for row in rows])
    worst = rows[0]
    label(86, 70, "DECODE THE STORM     /     GENERALIZATION", 23, COLORS[2], True)
    label(86, 145, f"Scores across {len(rows)} unseen maps", 58, bold=True)
    label(1830, 74, report["bot"], 29, TEXT, True, "rm")
    label(1830, 144, "Local synthetic scenarios", 27, MUTED, False, "rm")
    box(86, 213, 1748, 2, "#2D425A")
    for i, (name, key, color) in enumerate([
        ("AVERAGE", "avg_score", COLORS[0]), ("MINIMUM", "min_score", GOLD),
        ("WEIGHTED SCORE", "final_score", COLORS[2])
    ]):
        x = 88 + 565*i
        label(x, 279, name, 22, MUTED, True)
        label(x, 352, f"{agg[key]:.2f}", 64, color, True)

    left, right, bottom = 184, 1826, 815
    step = max(10, math.ceil(rows[-1]["score"]/40)*10)
    scale = 350 / (4*step)
    for i in range(5):
        y = bottom - i*step*scale
        label(left-26, y, str(i*step), 22, MUTED, False, "rm")
        box(left, y, right-left, 1, "#2E425C")
    gap = (right-left)/len(rows)
    for i, row in enumerate(rows):
        height = row["score"]*scale
        box(left+gap*(i+0.15), bottom-height, gap*0.70, height, GOLD if not i else COLORS[0], 3)
    avg_y = bottom - agg["avg_score"]*scale
    for x in range(left, right-12, 22):
        box(x, avg_y, 12, 3, "#E3ECF7")
    label(left+8, avg_y-30, f"Average   {agg['avg_score']:.2f}", 24, TEXT, True)
    label(left, 858, f"Lowest   /   Seed {worst['seed']}", 25, GOLD, True)
    label(right, 858, "Highest", 24, MUTED, False, "rm")
    box(86, 923, 1748, 2, "#2D425A")
    label(86, 991, f"Worst map     {worst['delivered']} of {worst['orders']} delivered     /     "
          f"{worst['crashes']} crashes     /     {worst['nfz']} NFZ hits", 27, TEXT, True)
    label(1830, 991, "70% average  +  30% minimum", 25, MUTED, False, "rm")
    save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", default="baseline")
    parser.add_argument("--v1", default="v1")
    parser.add_argument("--final", help="Benchmark tag for a confirmed final controller")
    parser.add_argument("--snapshot", action="store_true", help="Use saved matched scores instead of latest runs")
    parser.add_argument("--holdout", action="store_true", help="Also render the saved runs/qa/sweep.json")
    args = parser.parse_args()
    try:
        if args.snapshot or (not any(RUNS.glob("latest_*.json")) and not args.final):
            series = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        else:
            if args.v1 == "v1" and not (RUNS / "latest_v1.json").exists() and (RUNS / "latest_v1_early.json").exists():
                args.v1 = "v1_early"
            sources = {"Baseline": args.baseline, "V1 early" if args.v1 == "v1_early" else "V1": args.v1,
                       "Final" if args.final else "Current": args.final or "team_bot"}
            series = {}
            for name, tag in sources.items():
                path = RUNS / f"latest_{tag}.json"
                if name == "V1" and tag == "v1" and not path.exists():
                    continue
                series[name] = read_series(path)
        output = RUNS / "comparison_chart.png"
        render(series, output)
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT.write_text(json.dumps(series, indent=2) + "\n", encoding="utf-8")
        print(f"[visualize] Wrote {output} ({', '.join(series)})")
        if args.holdout:
            render_holdout(json.loads((RUNS / "qa/sweep.json").read_text(encoding="utf-8")),
                           RUNS / "holdout_chart.png")
        return 0
    except ImportError:
        print("Install Pillow with python -m pip install Pillow", file=sys.stderr)
    except (OSError, ValueError, KeyError) as exc:
        print(f"[visualize] {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
