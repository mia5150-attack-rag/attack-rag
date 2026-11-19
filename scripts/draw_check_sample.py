"""Role in the study: part of building the evaluation queries. It draws the 30 captures on which the hand-
written check set is used (D33).

Draw the seeded capture sample for the hand-written check set (QUERY_METHOD.md section 10, D33).

All 7 LSASS campaigns plus 23 single-technique captures, allocated across families in proportion
to their size (largest remainder), drawn with a fixed seed. Uses capture metadata only.
Writes data/labels/otrf/check_set_sample.csv and prints the allocation per family.

Usage, from the repository root:  python scripts/draw_check_sample.py [--seed 42]
"""
from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict

# The number of single-technique captures in the sample. With the 7 LSASS campaigns this gives the 30
# captures of the check set (D33).
N_SINGLE = 23


def main() -> None:
    """Draw the sample with a fixed seed and write it to data/labels/otrf/check_set_sample.csv."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    rows = list(csv.DictReader(open("data/labels/otrf/SELECTION.csv", newline="", encoding="utf-8")))
    # All LSASS campaigns are in the sample. The single-technique captures are grouped by family.
    camp = sorted(r["capture_id"] for r in rows if r["family"] == "LSASS-compound")
    fam = defaultdict(list)
    for r in rows:
        if r["family"] != "LSASS-compound":
            fam[r["family"]].append(r["capture_id"])
    # Share the 23 places among the families in proportion to their size. Each family first gets the whole
    # part of its share; the places left over go to the families with the largest remainders.
    total = sum(len(v) for v in fam.values())
    quota = {f: N_SINGLE * len(v) / total for f, v in fam.items()}
    alloc = {f: int(q) for f, q in quota.items()}
    for f in sorted(quota, key=lambda f: quota[f] - alloc[f], reverse=True)[: N_SINGLE - sum(alloc.values())]:
        alloc[f] += 1
    # Draw each family's captures at random, with the fixed seed. Families and captures are sorted first, so
    # the draw is reproducible.
    rng = random.Random(a.seed)
    picked = list(camp)
    for f in sorted(fam):
        picked += rng.sample(sorted(fam[f]), alloc[f])
    with open("data/labels/otrf/check_set_sample.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["capture_id", "seed"])
        for cid in picked:
            w.writerow([cid, a.seed])
    print("campaigns:", len(camp), "single-technique per family:", dict(sorted(alloc.items())), "total:", len(picked))


if __name__ == "__main__":
    main()
