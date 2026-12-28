"""Hypothetical changes, holding other scores fixed. No evidence is rewritten."""
from m2_common import analyze_cli, delta, final, groups
from score_diagnostics import LIMITS


def sensitivity(rows):
    rows = sorted(rows, key=lambda r: r["total_score"])
    scores = [r["total_score"] for r in rows]
    floor = scores[0]
    baseline = final(scores)
    ranked = []
    for i, row in enumerate(rows):
        other = scores[:i] + scores[i+1:]
        original = scores[i]
        if original > sum(LIMITS.values()):
            raise ValueError("Score exceeds the official theoretical bound")
        gains = {}
        for step in (10, 25, 50, 100):
            improved = min(original + step, sum(LIMITS.values()))
            after = final(scores[:i] + [improved] + scores[i+1:])
            gain = delta(baseline, after)
            gains[str(step)] = dict(score=improved, final=after, gain=gain,
                                    marginal=gain/(improved-original) if improved > original else None)
        ranked.append(dict(scenario=row["scenario"], score=original, gains=gains,
                           before_switch=max(0, min(other)-original) if other else None,
                           needs_investigation=bool(row.get("error")) or original == floor))
    return dict(final=baseline, bottleneck=floor, minimum=[r["scenario"] for r in rows
                                                         if r["total_score"] == floor],
                second=rows[1]["scenario"] if len(rows) > 1 else None,
                ranked=sorted(ranked, key=lambda m: -m["gains"]["50"]["gain"]))


def analyze(report):
    demo = [dict(scenario=f"example_{i}", total_score=score)
            for i, score in enumerate([450, 550, 570, 580, 590, 610, 650])]
    return dict(hypothetical=True, seven_map_demo=sensitivity(demo),
                suites={name: sensitivity(rows) for name, rows in groups(report).items()})


if __name__ == "__main__":
    analyze_cli(__doc__, analyze)
