"""Role in the study: produces the main results table and the difference between conditions that the claim rests on
(report Section 3.4 for the method; Sections 4.2 and 4.3 and Appendix G.2 for the results; D16).

Results table and paired comparison for scored runs.

Each run must have been scored with scripts/score_run.py (scores.json and scored_rows.jsonl in its
directory). Prints the headline F1 of every run, then, for each run in --runs, its difference from the
baseline run, paired by capture, with a bootstrap interval over captures (D3). Pooled numbers only.

For the project's claim, the baseline is the no-retrieval run and --runs holds the run of a retrieval condition
(system `rag`):
  python scripts/compare_runs.py --baseline runs/<unguided run> --runs runs/<rag run> runs/<keyword run>_as_run

All runs must be on the same split and cover the same questions. Cells read: difference [95% interval],
c = captures, then the number of captures where the run is higher / equal / lower than the baseline.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from attack_rag.eval.compare import compare, render_comparison
from attack_rag.eval.run import read_jsonl
from attack_rag.eval.score import COLUMNS, fmt


def load(run_dir: Path) -> tuple[dict, list[dict]]:
    """Read a scored run: its pooled scores and its per-query rows. Stops if the run has not been scored."""
    scores, rows = run_dir / "scores.json", run_dir / "scored_rows.jsonl"
    if not scores.exists() or not rows.exists():
        sys.exit(f"{run_dir} is not scored; run: python scripts/score_run.py --run-dir {run_dir}")
    return json.loads(scores.read_text(encoding="utf-8")), read_jsonl(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--runs", type=Path, nargs="+", required=True)
    ap.add_argument("--out", type=Path, help="write the comparison as JSON to this file")
    a = ap.parse_args()

    # Step 1. Load the runs and check that they are on the same split.
    base_scores, base_rows = load(a.baseline)
    loaded = [(d, *load(d)) for d in a.runs]
    for d, scores, _ in loaded:
        if scores["split"] != base_scores["split"]:
            sys.exit(f"{d} is on split {scores['split']}, the baseline on {base_scores['split']}")
    everything = [(a.baseline, base_scores, base_rows)] + loaded
    if any(s.get("dry_run") for _, s, _ in everything):
        print("A DRY RUN is among the inputs: plumbing check, not a result.")
    if any(c["coverage"]["missing"] for _, s, _ in everything for c in s["sets"].values()):
        print("A PARTIAL RUN is among the inputs.")

    # Step 2. For each query set: print the headline of every run, then each run's difference from the
    # baseline run.
    cols = [f"{g} {u}" for g, u in COLUMNS]
    report = {"split": base_scores["split"], "baseline": base_scores["run_id"], "sets": {}}
    for set_name in base_scores["sets"]:
        print(f"\n{set_name}, split {base_scores['split']}: headline F1 (sub-technique, published labels), "
              "mean by capture [95% bootstrap]")
        print(f"{'system (run)':<44}" + "".join(f"| {c:<32}" for c in cols))
        for _, scores, _ in everything:
            if set_name not in scores["sets"]:
                continue
            head = scores["sets"][set_name]["views"]["F1 sub-technique (headline)"]
            label = f"{scores['system']} ({scores['run_id']})"[:43]
            print(f"{label:<44}" + "".join(f"| {fmt(head[c]):<32}" for c in cols))
        report["sets"][set_name] = {}
        base = [r for r in base_rows if r["set"] == set_name]
        for d, scores, rows in loaded:
            if set_name not in scores["sets"]:
                continue
            try:
                comparison = compare([r for r in rows if r["set"] == set_name], base)
            except ValueError as error:
                sys.exit(f"{d} against the baseline, {set_name}: {error}")
            print()
            print(render_comparison(comparison, f"{scores['system']} minus {base_scores['system']}, paired by capture "
                                                f"({scores['run_id']} minus {base_scores['run_id']})"))
            report["sets"][set_name][scores["run_id"]] = comparison
    if a.out:
        a.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nwrote {a.out}")


if __name__ == "__main__":
    main()
