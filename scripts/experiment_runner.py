"""Run supplied controllers on identical fixed and validation maps, or reuse checked evidence."""
import argparse
from pathlib import Path

from compare_bots import compare, verify
from m2_common import bench, read, write
from virtual_leaderboard import evaluate_pool, generate_pool, simulate


def evaluate(bot, evidence, work, maps):
    if evidence:
        fixed = read(evidence)
        if (fixed["controller_sha256"] != bench.digest(bot.read_bytes())
                or fixed["engine_fingerprint"] != bench.ENGINE or fixed["benchmark_version"] != bench.VERSION):
            raise ValueError("Stale fixed benchmark")
    else:
        fixed = bench.evaluate(bot, bench.list_suite_paths("all", complete=True), "fixed", work / "cache")
    validation = evaluate_pool(work, "validation", maps, bot)
    if fixed["controller_sha256"] != validation["controller_sha256"]:
        raise ValueError("Bot changed during experiments")
    return fixed, validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot", type=Path, action="append", required=True, help="Reference first, then challengers")
    parser.add_argument("--fixed", type=Path, action="append", help="Optional fixed report for each bot in order")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if len(args.bot) < 2 or args.fixed and len(args.bot) != len(args.fixed):
        parser.error("Supply at least two bots and one report per bot if using --fixed")
    maps = generate_pool(args.work)["validation"]["maps"]
    rows = []
    for index, path in enumerate(args.bot):
        fixed, validation = evaluate(path.resolve(), args.fixed and args.fixed[index], args.work, maps)
        folder = args.out / str(index)
        write(folder / "fixed.json", fixed)
        write(folder / "candidate.json", validation)
        if not index:
            base, reference = fixed, validation
            decision = "REFERENCE"
            reasons = []
        else:
            write(folder / "base.json", reference)
            write(folder / "virtual.json", simulate(reference, validation, maps))
            result = compare(base, fixed, verify(path, fixed), {"validation": folder})
            write(folder / "comparison.json", result)
            decision, reasons = result["recommendation"], result["reasons"]
        summary = fixed["summary"]
        all_maps = bench.summarize_suite(fixed["results"] + validation["results"])
        row = dict(variant=path.name, sha256=fixed["controller_sha256"], public=summary["public"]["final"],
                   synthetic=summary["synthetic"]["final"], minimum=summary["synthetic"]["min"],
                   validation=validation["summary"]["validation"]["final"],
                   **{k: all_maps[k] for k in ("crashes", "nfz", "invalid", "max_cpu_ms", "errors")},
                   recommendation=decision, reasons=reasons)
        rows.append(row)
        print(row)
    write(args.out / "experiments.json", rows)


if __name__ == "__main__":
    main()
