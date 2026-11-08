"""Measure timestamp relationships across all 66 OTRF captures.

Analyzes @timestamp, UtcTime, and TimeCreated across all log channels to:
1. Measure the offset gap between @timestamp and TimeCreated per capture.
2. Verify if the offset is constant per capture and matches a standard host UTC offset.
3. Compare Sysmon UtcTime with @timestamp and TimeCreated.
4. Output results to offset_measurements.json and summary statistics.
"""
from __future__ import annotations

import csv
import json
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

RAW_DIR = Path("data/raw/otrf")
OUTPUT_DIR = Path("timestamp_alignment_2026-11-08")


def parse_iso_or_space(v: str | None) -> datetime | None:
    if not isinstance(v, str) or not v.strip():
        return None
    s = v.strip().replace("T", " ").rstrip("Z")
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[:26], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = list(csv.DictReader(open(RAW_DIR / "MANIFEST.csv", encoding="utf-8")))

    captures = defaultdict(list)
    for r in manifest:
        captures[r["capture_id"]].append(r)

    results = {}
    channel_summary = Counter()

    for cid, rows in captures.items():
        gaps_sec = Counter()
        sysmon_utc_vs_at_gaps = Counter()
        events_with_both_at_tc = 0
        events_with_sysmon_utc = 0
        chans_seen = Counter()

        for r in rows:
            with zipfile.ZipFile(RAW_DIR / r["file"]) as zf:
                for m in zf.infolist():
                    if m.filename.startswith("__MACOSX"):
                        continue
                    text = zf.read(m).decode("utf-8-sig", errors="replace")
                    for line in text.splitlines():
                        if not line.strip():
                            continue
                        try:
                            obj = json.loads(line)
                        except Exception:
                            continue

                        channel = str(obj.get("Channel") or "Unknown").lower()
                        chans_seen[channel] += 1
                        channel_summary[channel] += 1

                        at_dt = parse_iso_or_space(obj.get("@timestamp"))
                        tc_dt = parse_iso_or_space(obj.get("TimeCreated"))
                        utc_dt = parse_iso_or_space(obj.get("UtcTime"))

                        if at_dt and tc_dt:
                            events_with_both_at_tc += 1
                            # gap = @timestamp - TimeCreated
                            diff = (at_dt - tc_dt).total_seconds()
                            # Round to nearest second to absorb subsecond pipeline jitter
                            diff_rounded = round(diff)
                            gaps_sec[diff_rounded] += 1

                        if utc_dt and at_dt:
                            events_with_sysmon_utc += 1
                            sysmon_diff = round((at_dt - utc_dt).total_seconds())
                            sysmon_utc_vs_at_gaps[sysmon_diff] += 1

        # Determine dominant gap
        dominant_gap_hours = None
        is_constant_gap = False
        dominant_gap_sec = None

        if gaps_sec:
            top_gap_sec, count = gaps_sec.most_common(1)[0]
            pct = (count / events_with_both_at_tc) * 100
            dominant_gap_sec = top_gap_sec
            dominant_gap_hours = round(top_gap_sec / 3600, 2)
            # Constant if > 98% of events share this gap (allowing slight subsecond/clock step edge cases)
            is_constant_gap = pct >= 98.0

        results[cid] = {
            "capture_id": cid,
            "events_with_both_at_tc": events_with_both_at_tc,
            "dominant_gap_sec": dominant_gap_sec,
            "dominant_gap_hours": dominant_gap_hours,
            "is_constant_gap": is_constant_gap,
            "gap_distribution": dict(gaps_sec.most_common(5)),
            "sysmon_events": events_with_sysmon_utc,
            "sysmon_utc_vs_at_gap_dist": dict(sysmon_utc_vs_at_gaps.most_common(5)),
            "channels": dict(chans_seen.most_common()),
        }

    out_file = OUTPUT_DIR / "offset_measurements.json"
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    # Print summary table
    print(f"Measured {len(results)} captures. Saved details to {out_file}")
    hour_offsets = Counter(r["dominant_gap_hours"] for r in results.values() if r["dominant_gap_hours"] is not None)
    print("\nDominant Timezone Offsets (@timestamp - TimeCreated in hours):")
    for hours, c in hour_offsets.most_common():
        print(f"  {hours:+.1f} hours: {c} captures")

    constant_count = sum(1 for r in results.values() if r["is_constant_gap"])
    print(f"\nCaptures with constant offset (>= 98% concordance): {constant_count} / {len(results)}")

    # Check Sysmon UtcTime vs @timestamp
    perfect_sysmon_sync = sum(
        1 for r in results.values()
        if r["sysmon_events"] > 0 and r["sysmon_utc_vs_at_gap_dist"].get(0, 0) == r["sysmon_events"]
    )
    print(f"Captures where Sysmon UtcTime == @timestamp (0s diff): {perfect_sysmon_sync} / {sum(1 for r in results.values() if r['sysmon_events'] > 0)}")


if __name__ == "__main__":
    main()
