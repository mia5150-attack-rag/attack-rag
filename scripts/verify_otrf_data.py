"""Role in the study: reproducibility of the data (D27). It checks that every committed capture file matches
its recorded size and checksum.

Check every file in data/raw/otrf against MANIFEST.csv (size and SHA-256). Run from the repository root.

Exit status 0 when all files match and no unlisted zip is present, 1 otherwise.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

# The folder that holds the committed capture archives and their manifest.
RAW = Path("data/raw/otrf")


def main() -> int:
    """Check every archive against the manifest and report problems. Returns 0 when everything matches, 1
    otherwise.
    """
    rows = list(csv.DictReader(open(RAW / "MANIFEST.csv", newline="", encoding="utf-8")))
    problems = []
    # Every file listed in the manifest must exist with the recorded size and checksum.
    for r in rows:
        f = RAW / r["file"]
        if not f.is_file():
            problems.append(f"missing: {r['file']}")
            continue
        data = f.read_bytes()
        if len(data) != int(r["bytes"]) or hashlib.sha256(data).hexdigest() != r["sha256"]:
            problems.append(f"mismatch: {r['file']}")
    # No archive may be present that the manifest does not list.
    listed = {r["file"] for r in rows}
    for f in RAW.rglob("*.zip"):
        if f.relative_to(RAW).as_posix() not in listed:
            problems.append(f"not in manifest: {f.relative_to(RAW).as_posix()}")
    for p in problems:
        print(p)
    print(f"{len(rows)} files, {len({r['capture_id'] for r in rows})} captures, "
          f"{'OK' if not problems else f'{len(problems)} problems'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
