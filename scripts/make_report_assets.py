"""Role in the study: writes the tables of the final report from scored runs, so that no number in the report is
typed by hand (report Section 4.2, Table 1; Appendix G.1, Table G1; D16, D15). It can also draw a figure of the main
comparison, which the final report does not include.

Tables of the final report, and the optional figure.

Reads pooled files only: scores.json of each run (written by scripts/score_run.py) and, with --comparison, the
file written by scripts/compare_runs.py --out. It does not read scored_rows.jsonl, outputs or labels, and prints
no capture IDs, so the query writer may run it (D6).

For each query set it writes, to --out-dir:
  table_main_<set>.tex       headline F1 per condition and use case, and the difference rows (report Table 1)
  table_secondary_<set>.tex  technique level, expanded answer key, IDs only, without name-specific captures
  table_controls_<set>.tex   observed score, chance line and label-shuffle control per condition
  table_items_<set>.tex      answer-item counts (D8)
  table_splits_<set>.tex     incident by anchor type, advisory by answer position
  fig_main_<set>.pdf, .png   the main comparison with intervals, chance line and shuffled-label line
  assets.json                the runs the files were built from

Usage, from the repository root, after scoring each run:
  python scripts/compare_runs.py --baseline runs/<unguided run> --runs runs/<rag run> --out runs/comparison.json
  python scripts/make_report_assets.py --runs runs/<keyword run>_as_run runs/<unguided run> runs/<rag run> \
      --comparison runs/comparison.json --out-dir runs/report_test

Give one run per condition, all on the same split. The figure needs matplotlib (pip install -e ".[report]");
--no-figure writes the tables only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from attack_rag.eval.report import TABLES, main_table, to_latex, to_text


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=Path, nargs="+", required=True, help="scored run directories, one per condition")
    ap.add_argument("--comparison", type=Path, help="file written by scripts/compare_runs.py --out")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--no-figure", action="store_true", help="write the tables only")
    a = ap.parse_args()

    # Step 1. Load the pooled scores of each run.
    runs = []
    for d in a.runs:
        path = d / "scores.json"
        if not path.exists():
            sys.exit(f"{d} is not scored; run: python scripts/score_run.py --run-dir {d}")
        runs.append(json.loads(path.read_text(encoding="utf-8")))
    comparison = json.loads(a.comparison.read_text(encoding="utf-8")) if a.comparison else None
    if any(s.get("dry_run") for s in runs):
        print("A DRY RUN is among the inputs: plumbing check, not a result.")
    partial = [s["run_id"] for s in runs if any(c["coverage"]["missing"] for c in s["sets"].values())]
    if partial:
        print("A PARTIAL RUN is among the inputs: " + ", ".join(partial))

    # Step 2. For each query set that every run holds: build the tables, print them and write them as LaTeX.
    sets = [name for name in runs[0]["sets"] if all(name in s["sets"] for s in runs)]
    if not sets:
        sys.exit("the runs share no query set")
    a.out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for set_name in sets:
        for key, build in TABLES:
            try:
                table = build(runs, set_name, comparison) if build is main_table else build(runs, set_name)
            except ValueError as error:
                sys.exit(f"{set_name}, table {key}: {error}")
            print("\n" + to_text(table))
            path = a.out_dir / f"table_{key}_{set_name}.tex"
            path.write_text(to_latex(table, f"tab:{key}-{set_name}".replace("_", "-")), encoding="utf-8")
            written.append(path.name)
        # Step 3. Draw the figure of the main comparison.
        if not a.no_figure:
            try:
                from attack_rag.eval.figure import main_figure
                files = main_figure(runs, set_name, a.out_dir / f"fig_main_{set_name}")
            except ImportError:
                sys.exit('matplotlib is not installed; run: pip install -e ".[report]", or pass --no-figure')
            written += [f.name for f in files]

    # Step 4. Record which runs the files were built from.
    record = {"split": runs[0]["split"], "sets": sets, "files": written,
              "comparison_baseline": comparison["baseline"] if comparison else None,
              "runs": [{"run_id": s["run_id"], "system": s["system"], "dry_run": bool(s.get("dry_run")),
                        "partial": s["run_id"] in partial} for s in runs]}
    (a.out_dir / "assets.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"\nwrote {len(written)} files and assets.json to {a.out_dir}")


if __name__ == "__main__":
    main()
