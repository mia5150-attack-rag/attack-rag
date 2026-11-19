"""Role in the study: lets the keyword baseline be scored and checked with the same tools as the model conditions,
without running it again (D18, D15).

Convert a keyword-baseline run (runs/keyword/<split>-<stamp>/) into the evaluation runner's layout.

The result can be scored with scripts/score_run.py, which also runs the label-shuffle control (D15).
Nothing is rerun: the predictions are read as the baseline wrote them. One variant is converted, by
default the D18 headline (whole capture, k = 3). Reads no labels. Does not print predictions.

Usage, from the repository root:
  python scripts/convert_keyword_run.py --keyword-run runs/keyword/test-20261103T220000Z
  python scripts/score_run.py --run-dir runs/keyword/test-20261103T220000Z_as_run
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from attack_rag.baseline.keyword import WHOLE
from attack_rag.eval.run import OUTPUTS, outputs_from_keyword_predictions, read_jsonl


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keyword-run", type=Path, required=True, help="directory with predictions.jsonl and manifest.json")
    ap.add_argument("--variant", default=WHOLE)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--out", type=Path, help="default: <keyword run>_as_run")
    a = ap.parse_args()

    # Read the baseline run and keep the predictions of one setting.
    source = json.loads((a.keyword_run / "manifest.json").read_text(encoding="utf-8"))
    rows = outputs_from_keyword_predictions(read_jsonl(a.keyword_run / "predictions.jsonl"), a.variant, a.k)
    sets = sorted({r["set"] for r in rows})
    if source["split"] != "test":  # D5: the check set is scored on test captures only
        sets = [s for s in sets if s == "v0002"]
        rows = [r for r in rows if r["set"] in sets]
    out = a.out or a.keyword_run.with_name(a.keyword_run.name + "_as_run")
    if out.exists():
        sys.exit(f"{out} exists; not overwritten")
    out.mkdir(parents=True)
    with open(out / OUTPUTS, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    # Write a manifest in the runner's layout, carrying over the commit and the file checksums of the
    # original run.
    manifest = {
        "run_id": out.name, "status": "completed", "git_sha": source.get("commit"), "git_dirty": source.get("git_dirty"),
        "converted_from": {"keyword_run": a.keyword_run.name, "decision": "D18", "variant": a.variant, "k": a.k,
                           "utc": source.get("utc")},
        "evaluation": {"system": "keyword", "split": source["split"], "sets": sets, "dry_run": False,
                       "split_sha256": source["split_sha256"],
                       "query_files_sha256": {s: source["query_files_sha256"][s] for s in sets}},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"wrote {out}: {len(rows)} answers ({a.variant}, k={a.k}), split {source['split']}. "
          f"Score with: python scripts/score_run.py --run-dir {out}")


if __name__ == "__main__":
    main()
