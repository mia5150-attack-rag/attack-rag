"""Role in the study: produces the cleaned events of the seven development captures only, for retrieval work
that must not touch the test captures (D5).

Regenerate only the seven development captures; no test captures or labels are read.
"""
import argparse
import json
from pathlib import Path
import sys

# Import the existing cleaning entry point; do not reimplement its cleaning rules.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.clean_otrf_data import load_manifest, clean_capture_group
from attack_rag.ingest.index_runtime import development_capture_ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split-file", type=Path, default=Path("data/eval/splits/split_v1.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed/otrf"))
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    selected = development_capture_ids(args.split_file)
    if args.plan:
        print(json.dumps({"capture_ids": selected, "output_dir": str(args.output_dir)}, indent=2))
        return
    manifest = load_manifest(Path("data/raw/otrf/MANIFEST.csv"))
    if set(selected) - set(manifest):
        raise ValueError("A development capture is missing from the raw manifest")
    reports = {}
    for capture in selected:
        report = clean_capture_group(capture, manifest[capture], args.output_dir).to_dict()
        if not report["reconciled"]:
            raise ValueError(f"Cleaning counts do not reconcile for {capture}")
        reports[capture] = report
    report = {"selection": "dev", "captures_processed": len(reports), "per_capture": reports,
              "retained_events": sum(item["retained_events"] for item in reports.values())}
    (args.output_dir / "cleaning_report_dev.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Prepared {len(reports)} development captures, {report['retained_events']} retained events.")
    print("No test-capture events were opened. Saved cleaning_report_dev.json.")


if __name__ == "__main__":
    main()
