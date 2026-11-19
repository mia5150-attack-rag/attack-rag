"""Role in the study: part of data cleaning. It measures, for each capture and host, how far the collector's
timestamp is from true UTC, and writes the table of corrections that the cleaning step applies (D36;
docs/TIMESTAMP_OFFSETS.md).

Measure the @timestamp offset per (capture, host) from Sysmon events and validate it on Security 4688 (option A).

For every Sysmon event with both UtcTime (true UTC) and @timestamp, gap = @timestamp - UtcTime. When a host's
@timestamp is local time labelled Z, the gap is a whole number of hours. A (capture, host) offset is ACCEPTED only
if it passes the rules fixed below. Rules were set before the run and are not tuned to the result.

  ON_GRID    gap lies within GRID_TOL_S seconds of a whole number of hours
  ACCEPT     on-grid share of Sysmon events >= MIN_ON_GRID and the dominant hour holds >= MIN_DOMINANT of the on-grid
             events and the hour is within +-14
  VALIDATE   Security 4688 events matched to Sysmon event 1 on (process id, image) are compared after applying the
             accepted offset. This is a different channel from the one that defined the offset.

Writes configs/timestamp_offsets.json. Reads data/raw/otrf only (MANIFEST capture_id and file columns); never
data/labels or data/processed. Run: python scripts/measure_timestamp_offsets.py
"""
from __future__ import annotations

import csv
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

RAW = Path("data/raw/otrf")
OUT = Path("configs/timestamp_offsets.json")
# The acceptance rules of D36, fixed before the run: how close a gap must be to a whole number of hours
# (seconds), the share of a host's Sysmon events that must be that close, the share of those that must sit
# at one hour, the largest hour accepted as a time zone, and the tolerance of the validation check
# (seconds).
GRID_TOL_S = 60
MIN_ON_GRID = 0.95
MIN_DOMINANT = 0.99
MAX_HOUR = 14
VALID_TOL_S = 2
SYSMON = "microsoft-windows-sysmon/operational"


def epoch(v) -> float | None:
    """A timestamp as seconds since 1970, read as UTC whatever its suffix. None when the value is missing or
    unreadable.
    """
    if not isinstance(v, str) or not v.strip():
        return None
    s = v.strip().replace(" ", "T").rstrip("Z")
    try:
        return datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def host_of(o) -> str | None:
    """The lower-case name of the host that produced an event, or None."""
    for k in ("Hostname", "ComputerName"):
        v = o.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip().lower()
    return None


def pid_of(v) -> int | None:
    """A process ID as a number, read from hexadecimal (0x...) or decimal text. None when it cannot be read."""
    try:
        return int(v, 16) if isinstance(v, str) and v.lower().startswith("0x") else int(v)
    except (TypeError, ValueError):
        return None


def events(capture_rows):
    """Every event of one capture, read from its archives one line at a time. Lines that are not valid events
    are skipped.
    """
    for r in capture_rows:
        with zipfile.ZipFile(RAW / r["file"]) as zf:
            for m in zf.infolist():
                if m.filename.startswith("__MACOSX"):
                    continue
                for line in zf.read(m).decode("utf-8-sig", errors="replace").splitlines():
                    if line.strip():
                        try:
                            o = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(o, dict):
                            yield o


def measure_capture(rows):
    """Measure the offset of every host in one capture and check it.

    Returns one record per host: the counts, the dominant offset in hours, whether it is accepted under the
    rules above, the reason when it is rejected, and the result of the validation check.
    """
    gaps = defaultdict(Counter)           # host -> Counter(rounded gap seconds)
    hours = defaultdict(Counter)          # host -> Counter(hour) for on-grid events
    n_sys, n_grid = Counter(), Counter()
    non_sys = Counter()                   # host -> events with @timestamp and no UtcTime
    sys1 = defaultdict(lambda: defaultdict(list))   # host -> (pid, image) -> [UtcTime epochs]
    sec = defaultdict(lambda: defaultdict(list))    # host -> (pid, image) -> [@timestamp epochs]
    # Pass 1. Read every event once and collect what the rules need.
    for o in events(rows):
        h = host_of(o) or "?"
        at = epoch(o.get("@timestamp"))
        ut = epoch(o.get("UtcTime"))
        chan = str(o.get("Channel") or "").lower()
        # An event with both times is counted as a Sysmon event (UtcTime is a Sysmon field). Its gap is the
        # collector's time minus true UTC. Count it, and note whether the gap is a whole number of hours.
        if ut is not None and at is not None:
            gap = at - ut
            n_sys[h] += 1
            hr = round(gap / 3600)
            if abs(gap - 3600 * hr) <= GRID_TOL_S:
                n_grid[h] += 1
                hours[h][hr] += 1
            gaps[h][round(gap)] += 1
        elif at is not None and ut is None:
            non_sys[h] += 1
        # Keep the two records of each process start for the validation check: Sysmon event 1 (true UTC) and
        # Security event 4688 (collector's time).
        if chan == SYSMON and o.get("EventID") in (1, "1") and ut is not None:
            sys1[h][(pid_of(o.get("ProcessId")), str(o.get("Image") or "").lower())].append(ut)
        if chan == "security" and o.get("EventID") in (4688, "4688") and at is not None:
            sec[h][(pid_of(o.get("NewProcessId")), str(o.get("NewProcessName") or "").lower())].append(at)
    out = {}
    # Pass 2. Apply the acceptance rules host by host.
    for h in sorted(set(n_sys) | set(non_sys)):
        e = {"sysmon_events": n_sys[h], "non_sysmon_events_with_at": non_sys[h]}
        if n_sys[h]:
            e["on_grid_share"] = round(n_grid[h] / n_sys[h], 5)
            e["off_grid_events"] = n_sys[h] - n_grid[h]
            if hours[h]:
                (dh, dc), = hours[h].most_common(1)
                e["dominant_hour"] = dh
                e["dominant_share_on_grid"] = round(dc / n_grid[h], 5)
                e["hour_counts"] = {str(k): v for k, v in sorted(hours[h].items())}
            # Accepted when enough events sit on a whole hour, nearly all of them at the same hour, and that
            # hour is a possible time zone.
            ok = (n_sys[h] and n_grid[h] / n_sys[h] >= MIN_ON_GRID and hours[h]
                  and e["dominant_share_on_grid"] >= MIN_DOMINANT and abs(e["dominant_hour"]) <= MAX_HOUR)
            e["accepted"] = bool(ok)
            if not ok:
                e["reason"] = "off_grid" if n_grid[h] / n_sys[h] < MIN_ON_GRID else "unstable_or_out_of_range"
        else:
            e["accepted"] = False
            e["reason"] = "no_sysmon_on_host"
        # Validation on a channel that did not define the offset. Each Security 4688 event is matched to the
        # Sysmon event 1 with the same process ID and program. The two times should agree within 2 seconds
        # after the correction, and the count before the correction is kept for comparison.
        if e.get("accepted") and sec[h]:
            shift = -3600 * e["dominant_hour"]
            matched = before = after = 0
            for key, ats in sec[h].items():
                uts = sys1[h].get(key)
                if not uts or key[0] is None:
                    continue
                for a in ats:
                    nearest_raw = min(abs(a - u) for u in uts)
                    nearest_cor = min(abs(a + shift - u) for u in uts)
                    matched += 1
                    before += nearest_raw <= VALID_TOL_S
                    after += nearest_cor <= VALID_TOL_S
            e["validation_4688_vs_sysmon1"] = {"matched": matched, "within_2s_uncorrected": before,
                                              "within_2s_corrected": after}
        out[h] = e
    return out


def main():
    """Measure every capture in the manifest and write the table of offsets, with the rules used, to
    configs/timestamp_offsets.json.
    """
    rows = list(csv.DictReader(open(RAW / "MANIFEST.csv", encoding="utf-8")))
    caps = defaultdict(list)
    for r in rows:
        caps[r["capture_id"]].append(r)
    result = {"method": {"grid_tolerance_s": GRID_TOL_S, "min_on_grid_share": MIN_ON_GRID,
                         "min_dominant_share": MIN_DOMINANT, "max_abs_hour": MAX_HOUR, "validation_tolerance_s": VALID_TOL_S,
                         "gap_definition": "@timestamp - UtcTime; correction_seconds = -3600 * dominant_hour",
                         "raw_manifest_rows": len(rows)},
              "captures": {}}
    for i, cid in enumerate(sorted(caps), 1):
        result["captures"][cid] = measure_capture(caps[cid])
        print(f"{i}/{len(caps)} {cid}", file=sys.stderr)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
