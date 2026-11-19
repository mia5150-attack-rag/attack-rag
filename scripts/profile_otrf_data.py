"""Role in the study: data selection (docs/DATA_SELECTION.md). It prints pooled counts for the selected
captures, with nothing per capture.

Pooled structural profile of the committed OTRF selection. Run from the repository root.

Prints counts pooled over all 66 captures only: no per-capture or per-family output, so the
person building evaluation queries can read it without seeing which events belong to which
attack (D6, D25). It reads raw files only, never labels. Used for docs/CLEANING_WORKFLOW.md.
"""
from __future__ import annotations

import csv
import json
import zipfile
from collections import Counter
from pathlib import Path

RAW = Path("data/raw/otrf")


def main() -> None:
    rows = list(csv.DictReader(open(RAW / "MANIFEST.csv", newline="", encoding="utf-8")))
    c = Counter()
    channels, event_types, fields, timestamp_keys, tags = Counter(), Counter(), Counter(), Counter(), Counter()
    line_chars = []
    for r in rows:
        with zipfile.ZipFile(RAW / r["file"]) as z:
            members = z.infolist()
            c["zips"] += 1
            c["zips_with_several_members"] += len(members) > 1
            for m in members:
                c["json_members"] += 1
                b = z.read(m)
                try:
                    text = b.decode("utf-8-sig")
                except UnicodeDecodeError:
                    c["members_with_invalid_utf8"] += 1
                    text = b.decode("utf-8-sig", errors="replace")
                seen = set()
                for line in text.splitlines():
                    c["lines"] += 1
                    line_chars.append(len(line))
                    if line in seen:
                        c["exact_duplicate_lines_within_member"] += 1
                    seen.add(line)
                    try:
                        o = json.loads(line)
                    except json.JSONDecodeError:
                        c["invalid_json_lines"] += 1
                        continue
                    if not isinstance(o, dict):
                        c["non_object_lines"] += 1
                        continue
                    channels[o.get("Channel")] += 1
                    event_types[(o.get("Channel"), o.get("EventID"))] += 1
                    fields.update(o.keys())
                    timestamp_keys.update(k for k in ("TimeCreated", "@timestamp", "UtcTime", "EventTime") if k in o)
                    if "tags" in o:
                        tags[json.dumps(o["tags"])] += 1
                    if not isinstance(o.get("EventID"), int):
                        c["non_integer_EventID"] += 1
    line_chars.sort()
    for k, v in c.items():
        print(f"{k}: {v}")
    print("distinct fields:", len(fields))
    print("distinct (Channel, EventID):", len(event_types))
    print("timestamp keys present:", dict(timestamp_keys))
    print("tags values:", dict(tags))
    print("line characters: median", line_chars[len(line_chars) // 2],
          "p99", line_chars[int(len(line_chars) * 0.99)], "max", line_chars[-1])
    print("channels:")
    for k, v in channels.most_common():
        print(f"  {k}: {v}")
    print("top 25 (Channel, EventID):")
    for k, v in event_types.most_common(25):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
