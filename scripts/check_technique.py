"""Role in the study: a tool for the human spot check of the decoy exclusions (D32). The reviewer uses it to
look for traces of one technique in one capture.

Run every search pattern for one technique against one capture (spot check of the decoy exclusions).

Patterns come from docs/technique_search_patterns.csv: generic ways each technique shows up in Windows
host logs, written from ATT&CK, not from any capture. For each pattern this prints how many events
match and the first distinct matches with their source references; open one in full with
scripts/show_event.py. A match is not proof: the reviewer judges whether it is attack activity.
Output shows capture content: the person who writes the evaluation queries must not run this.

Usage, from the repository root:
  python scripts/check_technique.py <capture_id> <technique_id> [--max 8]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import zipfile
from pathlib import Path

RAW = Path("data/raw/otrf")
FIELDS = ("UtcTime", "Hostname", "User", "SubjectUserName", "TargetUserName", "Image", "NewProcessName",
          "ProcessId", "ParentImage", "CommandLine", "SourceImage", "TargetImage", "GrantedAccess",
          "TargetFilename", "TargetObject", "Details", "ImageLoaded", "DestinationIp", "DestinationPort",
          "ShareName", "RelativeTargetName", "ServiceName", "ServiceFileName", "ObjectName", "Properties",
          "LogonType", "ScriptBlockText", "Payload", "HostApplication", "Query", "Operation", "Message")


def summary(e: dict) -> str:
    parts = [f"{e.get('Channel')}/{e.get('EventID')}"]
    for k in FIELDS:
        v = e.get(k)
        if v not in (None, "", "-"):
            parts.append(f"{k}={' '.join(str(v).split())[:200]}")
    return " | ".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("capture_id")
    ap.add_argument("technique_id")
    ap.add_argument("--max", type=int, default=8)
    a = ap.parse_args()
    pats = [r for r in csv.DictReader(open("docs/technique_search_patterns.csv", newline="", encoding="utf-8"))
            if r["technique_id"] == a.technique_id]
    if not pats:
        raise SystemExit(f"no patterns for {a.technique_id}; see docs/technique_search_patterns.csv")
    files = [r["file"] for r in csv.DictReader(open(RAW / "MANIFEST.csv", encoding="utf-8"))
             if r["capture_id"] == a.capture_id]
    if not files:
        raise SystemExit(f"unknown capture {a.capture_id}")
    compiled = []
    for p in pats:
        pat = p["pattern"]
        if pat.startswith("(?="):
            pat = "^" + pat
        compiled.append((p, re.compile(pat, re.I)))
    hits = {i: {} for i in range(len(compiled))}
    counts = [0] * len(compiled)
    print(f"Scanning {len(files)} archive(s) for {a.capture_id} / {a.technique_id}...", flush=True)
    for f in files:
        with zipfile.ZipFile(RAW / f) as z:
            for m in z.infolist():
                for n, line in enumerate(z.read(m).decode("utf-8-sig", errors="replace").splitlines(), 1):
                    for i, (_, rx) in enumerate(compiled):
                        if rx.search(line):
                            counts[i] += 1
                            if len(hits[i]) < a.max:
                                try:
                                    s = summary(json.loads(line))
                                except json.JSONDecodeError:
                                    s = line[:300]
                                if s not in hits[i]:
                                    hits[i][s] = f"{Path(f).name}#{m.filename}:{n}"
    print(f"# {a.capture_id} / {a.technique_id}: {len(pats)} patterns")
    for i, (p, _) in enumerate(compiled):
        print(f"\n## {p['where_it_shows']}  ({counts[i]} matching events)")
        for s, ref in hits[i].items():
            print(f"[{ref}] {s}")


if __name__ == "__main__":
    main()
