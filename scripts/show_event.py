"""Role in the study: a tool for the human spot check (D25, D32). It prints the raw events that the exclusion
files and the spot-check sheet refer to.

Print raw events by the source references used in the exclusion files and spot-check sheet.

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
    ap.add_argument("--message", "-m", action="store_true", help="Print the formatted Message text with newlines")
    ap.add_argument("--full", "-f", action="store_true", help="Show all fields including empty ones")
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
        start_i = max(1, n - a.context)
        end_i = min(len(lines), n + a.context)
        for idx, i in enumerate(range(start_i, end_i + 1)):
            if idx > 0 and (a.message or a.context > 0):
                print("-" * 60)
            mark = ">>" if i == n else "  "
            try:
                e = json.loads(lines[i - 1])
                if a.message:
                    chan = e.get("Channel") or e.get("SourceName") or ""
                    eid = e.get("EventID", "")
                    hdr = f"{chan} | EventID {eid}".strip(" |")
                    if "Message" in e and str(e["Message"]).strip():
                        print(f"{mark} line {i} [{hdr}]:\n" + str(e["Message"]).strip())
                    else:
                        print(f"{mark} line {i} [{hdr}]:")
                        cat = e.get("Category") or ""
                        if cat:
                            print(f"  {cat}")
                        core_fields = [
                            "UtcTime", "TimeCreated", "Hostname", "User", "AccountName",
                            "Image", "CommandLine", "ParentImage", "ParentCommandLine",
                            "SourceImage", "TargetImage", "DestinationIp", "DestinationPort",
                            "SourceIp", "SourcePort", "Protocol", "TargetFilename", "TargetObject",
                            "GrantedAccess", "ServiceName", "ServiceFileName"
                        ]
                        for k in core_fields:
                            if k in e and e[k] not in (None, "", "-"):
                                print(f"  {k}: {e[k]}")
                else:
                    shown = e if a.full else {k: v for k, v in e.items() if v not in (None, "", "-")}
                    print(f"{mark} line {i}: " + json.dumps(shown, ensure_ascii=False))
            except json.JSONDecodeError:
                print(f"{mark} line {i}: (not valid JSON) {lines[i - 1][:500]}")


if __name__ == "__main__":
    main()
