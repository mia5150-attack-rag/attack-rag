"""Role in the study: part of building the evaluation queries. It prints the pooled outcome of the decoy-
exclusion review (docs/DECOY_EXCLUSION.md).

Print pooled results of the decoy-exclusion passes. Safe for the query writer: no per-capture output.

Usage, from the repository root:  python scripts/summarize_exclusions.py
"""
from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from pathlib import Path

L = Path("data/labels/otrf")
poolrows = list(csv.DictReader(open(L / "decoy_pool.csv", newline="", encoding="utf-8")))
pool = [r["technique_id"] for r in poolrows]
fam = {r["technique_id"]: r["family"] for r in poolrows}
legacy = {r["label_id_in_dataset"]: r["technique_id"] for r in poolrows}
sel = list(csv.DictReader(open(L / "SELECTION.csv", newline="", encoding="utf-8")))

for p in ("pass1", "pass2"):
    c = Counter()
    for r in sel:
        d = json.load(open(L / "exclusions" / p / f"{r['capture_id']}.json"))
        c["present"] += len(d["present"])
        c["unsure"] += len(d["unsure"])
        c["absent"] += len(d["absent"])
    print(f"{p}: judgements present {c['present']}, unsure {c['unsure']}, absent {c['absent']}")

res = Counter()
for r in sel:
    for x in json.load(open(L / "exclusions" / "pass2" / f"{r['capture_id']}.json")).get("resolved", []):
        res[x.get("to")] += 1
print("pass2 resolutions of pass1 'unsure':", dict(res))

elig, nosib = [], 0
excl = {r["capture_id"]: set(r["excluded"].split()) for r in csv.DictReader(open(L / "decoy_exclusions.csv"))}
for r in sel:
    labels = {legacy.get(x, x) for x in r["labels"].split()}
    e = [t for t in pool if t not in labels and t not in excl[r["capture_id"]]]
    elig.append(len(e))
    fams = {fam[x] for x in labels if x in fam}
    nosib += not any(fam[t] in fams for t in e)
print(f"eligible decoys per capture: min {min(elig)}, median {statistics.median(elig)}, max {max(elig)}; "
      f"captures with none: {sum(x == 0 for x in elig)}; without a same-family near-miss: {nosib}")
