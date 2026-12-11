"""Role in the study: stage 2 of the evaluation. It scores the saved answers of one run with the study's metric and runs
the label-shuffle control (proposal Section 4, Table 1; report Sections 3.4 and 4.1, and Appendix E.3; D37).

Scoring stage of the evaluation: score one run's outputs.jsonl and print pooled results.

Reads the run directory written by scripts/run_eval.py, the frozen questions, the split, the gold files
under data/labels/otrf/ and the ATT&CK bundle at mitre/cti 8543c5b (downloaded to data/raw/ if missing,
SHA-256 checked). CPU only. The console shows pooled numbers only, no capture IDs.
Writes scores.json (pooled) and scored_rows.jsonl (per query; the query writer does not open it) to the
run directory. Also runs the label-shuffle control (D15, eval/controls.py) and, with --review-sample,
writes hand_review_sample.csv for the hand review by a team member who is not the query writer (D6).

Usage, from the repository root:
  python scripts/score_run.py --run-dir runs/<run id>
  python scripts/score_run.py --run-dir runs/<run id> --allow-partial      # unfinished run, marked partial
  python scripts/score_run.py --run-dir runs/<run id> --review-sample      # also write the hand-review sheet
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from attack_rag.eval.controls import (
    REVIEW_COLUMNS,
    label_shuffle_control,
    render_shuffle,
    review_sheet,
    sample_for_review,
)
from attack_rag.eval.resolve import load_catalogue
from attack_rag.eval.run import OUTPUTS, load_questions, read_jsonl, read_outputs
from attack_rag.eval.score import check_coverage, render, score_outputs, summarise

# Inputs: the ATT&CK file at the pinned version, the answer-key folder, the queries and the split.
ATTACK = Path("data/raw/enterprise-attack-8543c5b.json")
ATTACK_URL = "https://raw.githubusercontent.com/mitre/cti/8543c5b/enterprise-attack/enterprise-attack.json"
ATTACK_SHA = "f7eaf37fe53b50404084fe1fe67237278f7317e61c11ad550295722d13ede259"
LAB = Path("data/labels/otrf")
QUERIES = Path("data/eval/queries")
SPLIT = Path("data/eval/splits/split_v1.csv")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ensure_attack() -> None:
    if not ATTACK.exists():
        print("downloading ATT&CK 8543c5b ...")
        ATTACK.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(ATTACK_URL, ATTACK)
    if sha256(ATTACK) != ATTACK_SHA:
        sys.exit(f"{ATTACK} does not match the pinned SHA-256; delete it and rerun to download again.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--allow-partial", action="store_true", help="score a run with unanswered questions")
    ap.add_argument("--shuffles", type=int, default=200, help="label-shuffle permutations; 0 skips the control")
    ap.add_argument("--review-sample", action="store_true", help="write hand_review_sample.csv (D15)")
    ap.add_argument("--review-n", type=int, default=10, help="answers in the hand-review sample")
    a = ap.parse_args()

    # Step 1. Read the run's manifest and confirm that the split and query files are the ones the run used.
    manifest = json.loads((a.run_dir / "manifest.json").read_text())
    ev = manifest["evaluation"]
    split, sets = ev["split"], ev["sets"]
    if sha256(SPLIT) != ev["split_sha256"]:
        sys.exit("the split file differs from the one the run used")
    for s in sets:
        if sha256(QUERIES / f"{s}_queries.jsonl") != ev["query_files_sha256"][s]:
            sys.exit(f"the {s} question file differs from the one the run used")

    # Step 2. Load ATT&CK, the split, the name-specific captures (D22) and the run's answers.
    ensure_attack()
    catalogue = load_catalogue(ATTACK)
    with open(SPLIT, encoding="utf-8", newline="") as f:
        split_of = {r["capture_id"]: r["split"] for r in csv.DictReader(f)}
    with open(LAB / "name_specific_captures.csv", encoding="utf-8", newline="") as f:
        named = {r["capture_id"] for r in csv.DictReader(f)}
    outputs = read_outputs(a.run_dir / OUTPUTS)

    print(f"run {manifest['run_id']}: system {ev['system']}, split {split}, commit {manifest.get('git_sha')}, "
          f"git_dirty at start {manifest.get('git_dirty')}, status {manifest.get('status')}")
    if ev.get("dry_run"):
        print("DRY RUN: no model was called. These numbers are a plumbing check, not a result.")

    report = {"run_id": manifest["run_id"], "system": ev["system"], "split": split, "dry_run": ev.get("dry_run"),
              "attack_sha256": ATTACK_SHA, "sets": {}}
    scored_rows, all_questions = [], []
    # Step 3. For each query set: check coverage, score, print the pooled table and run the label-shuffle
    # control.
    for s in sets:
        questions = load_questions(QUERIES / f"{s}_queries.jsonl", s)
        gold = [dict(g, set=s) for g in read_jsonl(LAB / f"{s}_query_gold.jsonl")
                if split_of[g["capture_id"]] == split]
        outs = [o for o in outputs if o.get("set", "") == s]
        cov = check_coverage(outs, gold)
        print(f"\n{s}: {cov['answered']} of {cov['gold']} questions answered")
        if cov["unexpected"]:
            sys.exit(f"{cov['unexpected']} outputs match no gold row for this split; wrong run directory?")
        if cov["missing"] and not a.allow_partial:
            sys.exit(f"{cov['missing']} questions unanswered; resume the run, or pass --allow-partial")
        rows = score_outputs(outs, gold, questions, catalogue)
        summary = summarise(rows, named)
        partial = " PARTIAL RUN." if cov["missing"] else ""
        print(render(summary, f"{s}, sub-technique level, published labels unless stated. Mean by capture "
                              f"[95% bootstrap over captures]; c = captures, q = queries.{partial}"))
        report["sets"][s] = {"coverage": cov, **summary}
        if a.shuffles:
            control = label_shuffle_control(outs, gold, questions, catalogue, n_shuffles=a.shuffles)
            print(render_shuffle(control, f"Label-shuffle control (D15), {a.shuffles} capture-level permutations, "
                                          "headline F1. p = share of shuffles at or above the observed score."))
            report["sets"][s]["label_shuffle"] = control
        scored_rows += rows
        all_questions += questions

    # Step 4. Save the pooled scores and the per-query rows.
    (a.run_dir / "scores.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with open(a.run_dir / "scored_rows.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in scored_rows)
    print(f"\nwrote scores.json and scored_rows.jsonl to {a.run_dir}; do not open scored_rows.jsonl (D6)")

    # Step 5 (on request). Write the sheet for the hand review of answers (D15).
    if a.review_sample:
        sheet = a.run_dir / "hand_review_sample.csv"
        if sheet.exists():
            sys.exit(f"{sheet} exists and may hold a reviewer's notes; not overwritten")
        sample = sample_for_review(outputs, a.review_n, seed=5150)
        with open(sheet, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS)
            writer.writeheader()
            writer.writerows(review_sheet(sample, all_questions, catalogue))
        print(f"wrote {sheet} ({len(sample)} answers, seed 5150); for Michael or Xin, not the query writer (D6)")


if __name__ == "__main__":
    main()
