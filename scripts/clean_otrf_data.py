"""Role in the study: the data-cleaning run (report Section 3.1). It turns the committed raw capture archives
into cleaned events, one file per capture, and writes the report that shows every line is accounted for
(docs/CLEANING_REPORT.md).

Clean raw OTRF captures and write envelope JSONL files and reconciliation report.

Follows docs/CLEANED_EVENT_SPEC.md and docs/CLEANING_WORKFLOW.md.
Usage:
    python scripts/clean_otrf_data.py [--capture-id ID] [--sample N] [--output-dir DIR]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

# Let the script run without installing the package first.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from attack_rag.ingest.clean import CleaningReport, clean_capture_archive, load_offset_table

RAW_DIR = Path("data/raw/otrf")
DEFAULT_OUTPUT_DIR = Path("data/processed/otrf")


# The measured time corrections (D36), loaded once.
OFFSETS = load_offset_table()  # configs/timestamp_offsets.json (D36)


def load_manifest(manifest_path: Path) -> dict[str, list[dict[str, str]]]:
    """Read MANIFEST.csv and group its rows by capture. A capture can consist of several archive files (D28)."""
    with manifest_path.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        captures: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in reader:
            captures[row["capture_id"]].append(row)
    return captures


def verify_archive(archive_path: Path, expected_bytes: int, expected_sha: str) -> None:
    """Stop if an archive is missing or does not match the size and checksum recorded in the manifest (D27)."""
    if not archive_path.is_file():
        raise FileNotFoundError(f"Missing archive: {archive_path}")
    data = archive_path.read_bytes()
    if len(data) != expected_bytes:
        raise ValueError(f"Size mismatch for {archive_path}: {len(data)} != {expected_bytes}")
    actual_sha = hashlib.sha256(data).hexdigest()
    if actual_sha != expected_sha:
        raise ValueError(f"SHA-256 mismatch for {archive_path}: {actual_sha} != {expected_sha}")


def clean_capture_group(
    capture_id: str,
    manifest_rows: list[dict[str, str]],
    output_dir: Path,
    verify: bool = True,
) -> CleaningReport:
    """Clean every archive of one capture and write the cleaned events to <capture_id>.jsonl. Returns the
    capture's counts.
    """
    report = CleaningReport(capture_id=capture_id)
    out_file = output_dir / f"{capture_id}.jsonl"
    output_dir.mkdir(parents=True, exist_ok=True)

    with out_file.open("w", encoding="utf-8") as out_stream:
        for row in manifest_rows:
            archive_path = RAW_DIR / row["file"]
            # Check the archive against the manifest before reading it.
            if verify:
                verify_archive(
                    archive_path,
                    expected_bytes=int(row["bytes"]),
                    expected_sha=row["sha256"],
                )
            events, _ = clean_capture_archive(
                archive_path=archive_path,
                capture_id=capture_id,
                archive_sha256=row["sha256"],
                report=report,
                offsets=OFFSETS,
            )
            for ev in events:
                out_stream.write(json.dumps(ev) + "\n")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-id", help="Clean only this capture ID")
    parser.add_argument("--sample", type=int, help="Clean only the first N captures")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Target directory for cleaned .jsonl files",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip SHA-256 archive hash verification",
    )
    args = parser.parse_args()

    # Step 1. Read the manifest and decide which captures to clean.
    manifest_path = RAW_DIR / "MANIFEST.csv"
    if not manifest_path.is_file():
        print(f"Error: {manifest_path} not found.", file=sys.stderr)
        return 1

    captures = load_manifest(manifest_path)
    capture_ids = list(captures.keys())

    if args.capture_id:
        if args.capture_id not in captures:
            print(f"Error: capture '{args.capture_id}' not in manifest.", file=sys.stderr)
            return 1
        capture_ids = [args.capture_id]
    elif args.sample:
        capture_ids = capture_ids[: args.sample]

    print(f"Starting cleaning for {len(capture_ids)} captures...")
    start_time = time.time()

    # Step 2. Clean each capture and add its counts to the totals.
    pooled_report = {
        "captures_processed": 0,
        "total_lines_read": 0,
        "total_retained_events": 0,
        "total_duplicates_dropped": 0,
        "total_quarantined": 0,
        "total_blank_lines_skipped": 0,
        "total_collector_fields_stripped": 0,
        "per_capture": {},
    }

    for i, cid in enumerate(capture_ids, start=1):
        rows = captures[cid]
        report = clean_capture_group(
            capture_id=cid,
            manifest_rows=rows,
            output_dir=args.output_dir,
            verify=not args.no_verify,
        )
        rep_dict = report.to_dict()
        pooled_report["captures_processed"] += 1
        pooled_report["total_lines_read"] += rep_dict["lines_read"]
        pooled_report["total_retained_events"] += rep_dict["retained_events"]
        pooled_report["total_duplicates_dropped"] += rep_dict["duplicates_dropped"]
        pooled_report["total_quarantined"] += rep_dict["quarantined"]
        pooled_report["total_blank_lines_skipped"] += rep_dict["blank_lines_skipped"]
        pooled_report["total_collector_fields_stripped"] += rep_dict["collector_fields_stripped"]
        pooled_report["per_capture"][cid] = rep_dict

        # A capture reconciles when lines read = events kept + duplicates dropped + lines set aside + blank
        # lines.
        if not rep_dict["reconciled"]:
            print(f"WARNING: Count mismatch in {cid}!", file=sys.stderr)

        if i % 10 == 0 or i == len(capture_ids):
            print(
                f"[{i}/{len(capture_ids)}] {cid}: {rep_dict['lines_read']} lines in -> "
                f"{rep_dict['retained_events']} retained, {rep_dict['duplicates_dropped']} dupes dropped"
            )

    elapsed = time.time() - start_time
    pooled_report["elapsed_seconds"] = round(elapsed, 2)

    # Step 3. Write the report with the totals and the counts per capture.
    report_file = args.output_dir / "cleaning_report.json"
    with report_file.open("w", encoding="utf-8") as f:
        json.dump(pooled_report, f, indent=2)

    print(f"\nDone in {elapsed:.1f}s. Report written to {report_file}")
    print(
        f"Summary: {pooled_report['total_lines_read']} lines read, "
        f"{pooled_report['total_retained_events']} retained, "
        f"{pooled_report['total_duplicates_dropped']} duplicates dropped, "
        f"{pooled_report['total_quarantined']} quarantined."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
