"""Print raw events by the source references used in the exclusion files and spot-check sheet.

A reference looks like  <zip file name>#<json member>:<line>  (the brackets are optional).
Pass one or more, separated by spaces. Add --context N to also print N events before and after.
Output shows capture content: the person who writes the evaluation queries must not run this.

Usage, from the repository root:
  python scripts/show_event.py "[some_capture.zip#some_capture.json:1234]" [--context 2]
"""
from __future__ import annotations

import argparse
import csv
import json
import zipfile
from pathlib import Path

RAW = Path("data/raw/otrf")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("refs", nargs="+")
    ap.add_argument("--context", type=int, default=0)
    a = ap.parse_args()
    by_name = {Path(r["file"]).name: r["file"] for r in csv.DictReader(open(RAW / "MANIFEST.csv", encoding="utf-8"))}
    for ref in a.refs:
        ref = ref.strip().strip("[],")
        zname, rest = ref.split("#", 1)
        member, line = rest.rsplit(":", 1)
        n = int(line)
        with zipfile.ZipFile(RAW / by_name[zname]) as z:
            lines = z.read(member).decode("utf-8-sig", errors="replace").splitlines()
        print(f"=== {ref}")
        for i in range(max(1, n - a.context), min(len(lines), n + a.context) + 1):
            mark = ">>" if i == n else "  "
            try:
                e = json.loads(lines[i - 1])
                shown = {k: v for k, v in e.items() if v not in (None, "", "-")}
                print(f"{mark} line {i}: " + json.dumps(shown, ensure_ascii=False))
            except json.JSONDecodeError:
                print(f"{mark} line {i}: (not valid JSON) {lines[i - 1][:500]}")


if __name__ == "__main__":
    main()
