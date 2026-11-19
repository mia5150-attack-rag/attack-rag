"""Role in the study: the two-day trial (proposal Section 4, trial run). It fetches and checks the single
capture the trial used.

Rebuild and inspect the pinned trial log input; run from the repository root.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

from attack_rag.ingest.parse import parse_capture

CAPTURE_ID = "SDWIN-201018195009"
COMMIT = "d9d40ef123d2c87d5d3df28c96bcab4f0faccc87"
ARCHIVE = "psh_lsass_memory_dump_comsvcs.zip"
MEMBER = "psh_lsass_memory_dump_comsvcs_2020-10-18T19500924.json"
SHA256 = "0af9e920220d746432f0972be83ad057629695540aecd68c15869d190786e1ae"
URL = (
    f"https://raw.githubusercontent.com/OTRF/Security-Datasets/{COMMIT}/"
    f"datasets/atomic/windows/credential_access/host/{ARCHIVE}"
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/trial"))
    args = parser.parse_args()
    archive_path = args.output_dir / ARCHIVE
    if archive_path.exists():
        payload = archive_path.read_bytes()
    else:
        with urlopen(URL, timeout=60) as response:
            payload = response.read()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != SHA256:
        raise ValueError(f"Archive checksum mismatch: expected {SHA256}, got {digest}")
    with ZipFile(io.BytesIO(payload)) as archive:
        if archive.namelist() != [MEMBER]:
            raise ValueError(f"Unexpected ZIP contents: {archive.namelist()}")
        log_bytes = archive.read(MEMBER)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if not archive_path.exists():
        archive_path.write_bytes(payload)
    log_path = args.output_dir / MEMBER
    if log_path.exists() and log_path.read_bytes() != log_bytes:
        raise ValueError(f"Existing log differs from verified archive: {log_path}")
    if not log_path.exists():
        log_path.write_bytes(log_bytes)
    events = list(parse_capture(log_path, CAPTURE_ID))
    if len(events) != 184:
        raise ValueError(f"Expected 184 trial events, found {len(events)}")
    print(json.dumps({
        "source_url": URL, "archive_sha256": digest,
        "log_path": str(log_path), "events": len(events),
        "channels": dict(Counter(event.raw.get("Channel") for event in events)),
        "distinct_fields": len({key for event in events for key in event.raw}),
        "examples": [{"source_line": row, "event": events[row - 1].raw}
                     for row in (1, 17, 107)],
    }, indent=2))


if __name__ == "__main__":
    main()
