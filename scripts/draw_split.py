"""Role in the study: fixes which captures are development captures and which are test captures, before any
prompt or retrieval work (D5).

Draw the development/test split by capture (D5, option A) and write data/eval/splits/split_v1.csv.

The output file lists capture IDs and their split only (no family or labels). The console prints
pooled counts only, so the query writer can run this and commit the file without opening it.

Usage, from the repository root:  python scripts/draw_split.py [--seed 5150] [--dry-run]
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from attack_rag.eval.split import draw_split

# Inputs and output. TRIAL is the capture used in the two-day trial, which is placed in development (see
# eval/split.py).
LAB = Path("data/labels/otrf")
OUT = Path("data/eval/splits/split_v1.csv")
TRIAL = "SDWIN-201018195009"


def main() -> None:
    """Draw the split with a fixed seed, print pooled counts, and write the split file unless this is a dry
    run.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=5150)
    ap.add_argument("--dry-run", action="store_true", help="draw and print counts, write nothing")
    a = ap.parse_args()
    # Step 1. Read each capture's family (the only metadata used) and the check-set sample.
    family_of = {r["capture_id"]: r["family"]
                 for r in csv.DictReader(open(LAB / "SELECTION.csv", newline="", encoding="utf-8"))}
    sample = {r["capture_id"] for r in csv.DictReader(open(LAB / "check_set_sample.csv", encoding="utf-8"))}
    # Step 2. Draw the split. The rule itself is in eval/split.py.
    split = draw_split(family_of, sample, TRIAL, a.seed)

    # Step 3. Print pooled counts: captures per split and per family, and queries per split and use case. No
    # capture ID is printed.
    fam_counts = Counter((family_of[c], s) for c, s in split.items())
    print("captures:", dict(Counter(split.values())))
    print("per family (dev/test):",
          {f: f"{fam_counts[(f, 'dev')]}/{fam_counts[(f, 'test')]}" for f in sorted(set(family_of.values()))})
    print("trial capture in check sample:", TRIAL in sample)
    for name in ("v0002", "check_v1"):
        qs = [json.loads(line) for line in open(f"data/eval/queries/{name}_queries.jsonl", encoding="utf-8")]
        c = Counter((split[q["capture_id"]], q["use"]) for q in qs)
        print(f"{name} queries:", {k: c[k] for k in sorted(c)})
    # Step 4. Write the split file: capture ID, split and seed. It carries no labels.
    if not a.dry_run:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with open(OUT, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["capture_id", "split", "seed"])
            for cid, s in split.items():
                w.writerow([cid, s, a.seed])
        print("wrote", OUT)


if __name__ == "__main__":
    main()
