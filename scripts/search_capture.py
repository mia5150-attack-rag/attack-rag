"""Role in the study: a tool for the decoy-exclusion review (D32). It searches one capture's raw events for a
pattern.

Search one capture's raw events for a pattern and print compact matches with source references.

For the decoy-exclusion second pass: checks a specific technique against the full capture instead
of the truncated evidence summary. Output shows capture content: the person who writes the evaluation
queries must not run this script or read its output (D6, D25).

Usage, from the repository root:
  python scripts/search_capture.py <capture_id> <regex> [--event-ids 1,4688] [--max 60]
The regex is matched case-insensitively against the whole event (JSON text). Identical matches are
collapsed with a count. Each match prints its reference, channel, event ID and the main fields.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import zipfile
from pathlib import Path

RAW = Path("data/raw/otrf")
FIELDS = ("UtcTime", "TimeCreated", "Hostname", "User", "SubjectUserName", "TargetUserName", "Image",
          "NewProcessName", "ProcessId", "NewProcessId", "ParentImage", "ParentProcessName", "CommandLine",
          "SourceImage", "TargetImage", "GrantedAccess", "TargetFilename", "TargetObject", "Details",
          "ImageLoaded", "DestinationIp", "DestinationPort", "PipeName", "ShareName", "RelativeTargetName",
          "ServiceName", "ServiceFileName", "TaskName", "ObjectName", "Properties", "LogonType", "IpAddress",
          "ScriptBlockText", "Payload", "HostApplication", "Query", "Operation")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("capture_id")
    ap.add_argument("regex")
    ap.add_argument("--event-ids", default="")
    ap.add_argument("--max", type=int, default=60)
    a = ap.parse_args()
    pat = re.compile(a.regex, re.I)
    ids = {int(x) for x in a.event_ids.split(",") if x.strip()}
    files = [r["file"] for r in csv.DictReader(open(RAW / "MANIFEST.csv", newline="", encoding="utf-8"))
             if r["capture_id"] == a.capture_id]
    if not files:
        raise SystemExit(f"unknown capture {a.capture_id}")
    seen: dict[str, list] = {}
    total = 0
    for f in files:
        with zipfile.ZipFile(RAW / f) as z:
            for m in z.infolist():
                for i, line in enumerate(z.read(m).decode("utf-8-sig", errors="replace").splitlines(), 1):
                    if not pat.search(line):
                        continue
                    try:
                        e = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if ids and e.get("EventID") not in ids:
                        continue
                    total += 1
                    parts = [f"{e.get('Channel')}/{e.get('EventID')}"]
                    for k in FIELDS:
                        v = e.get(k)
                        if v not in (None, "", "-"):
                            v = " ".join(str(v).split())
                            parts.append(f"{k}={v[:300]}")
                    key = " | ".join(p for p in parts if not p.startswith(("UtcTime=", "TimeCreated=")))
                    if key in seen:
                        seen[key][1] += 1
                    else:
                        seen[key] = [f"{Path(f).name}#{m.filename}:{i}", 1, " | ".join(parts)]
    print(f"# {a.capture_id}: {total} matching events, {len(seen)} distinct")
    for k, (ref, n, text) in enumerate(seen.values()):
        if k >= a.max:
            print(f"... {len(seen) - a.max} more distinct matches; narrow the pattern")
            break
        print(f"[{ref}] x{n} {text}")


if __name__ == "__main__":
    main()
