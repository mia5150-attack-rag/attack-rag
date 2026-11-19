"""Role in the study: data selection. It applies the selection rule to the public dataset and reproduces the 66
captures of the study (proposal Section 5, "manageable subset of techniques and log sources"; D26).

Apply the capture selection rule (docs/DATA_SELECTION.md, decision D26) to an OTRF checkout.

One-off provenance tool. It reads only capture metadata YAML, never event files, so the rule
can be checked by anyone without looking at the data. It writes:

  data/raw/otrf/MANIFEST.csv          one row per log file: capture, path, source URL, size, SHA-256
  data/raw/otrf/<dataset path>        the original zip files, copied unchanged
  data/labels/otrf/SELECTION.csv      one row per capture: family, labels, title (ground truth)
  data/labels/otrf/metadata/*.yaml    the original metadata files (ground truth)

The raw manifest deliberately carries no labels or family names: ingest reads raw/, only the
evaluation code reads labels/ (D4). File paths still name the technique, so paths must never
reach the index or prompts.

Usage, from the repository root:
  git clone --filter=blob:none https://github.com/OTRF/Security-Datasets <checkout>
  git -C <checkout> checkout d9d40ef123d2c87d5d3df28c96bcab4f0faccc87
  python scripts/select_otrf_captures.py <checkout>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import yaml

# The exact version of the public dataset that the study uses, and the threshold of the selection rule: a
# technique family needs at least this many single-label captures.
COMMIT = "d9d40ef123d2c87d5d3df28c96bcab4f0faccc87"
MIN_CAPTURES = 6

# Captures dropped because the published label does not match the capture's title and tool (D26). Keeping a
# wrong label would mark a system that reads the evidence correctly as wrong.
EXCLUDED = {
    "SDWIN-190319145126": "Rubeus ASKTGT requests Kerberos tickets; label T1003.003 (NTDS) does not match",
    "SDWIN-200921230246": "Rubeus ASKTGT requests Kerberos tickets; label T1003.003 (NTDS) does not match",
    "SDWIN-201028191914": "Windows Vault credential read; label T1055 (process injection) does not match",
}

# A file link in the dataset's metadata that points to a file that does not exist at the pinned version. The
# file with the matching name is used instead.
LINK_FIXES = {
    "datasets/atomic/windows/credential_access/host/cmd_copy_ntds_from_volume_shadow_copy.zip":
        "datasets/atomic/windows/credential_access/host/cmd_dumping_ntds_dit_file_volume_shadow_copy.zip",
}


def labels_of(meta: dict) -> list[str]:
    """The ATT&CK labels of one capture, from its metadata: 'T1003.001' for a sub-technique, 'T1003' for a
    parent technique.
    """
    out = set()
    for m in meta.get("attack_mappings") or []:
        t, s = m.get("technique"), m.get("sub-technique")
        if t:
            out.add(f"{t}.{s}" if s else t)
    return sorted(out)


def host_paths(meta: dict) -> list[str]:
    """The host log files of one capture, as paths inside the dataset.

    Network files are left out: the study uses host logs only. One capture (SDWIN-200806031938) lists a
    network file with type Host, so the folder name is checked as well.
    """
    paths = []
    for f in meta.get("files") or []:
        if f.get("type") != "Host":
            continue
        m = re.search(r"/master/(datasets/.*)$", f.get("link") or "")
        if not m or "/network/" in m.group(1):
            continue
        paths.append(LINK_FIXES.get(m.group(1), m.group(1)))
    return paths


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("checkout", type=Path, help="OTRF Security-Datasets checkout at the pinned commit")
    ap.add_argument("--repo-root", type=Path, default=Path("."))
    args = ap.parse_args()
    src = args.checkout

    # Step 1. Refuse to run on any other version of the dataset.
    head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head != COMMIT:
        raise SystemExit(f"checkout is at {head or 'unknown'}, expected {COMMIT}")

    # Step 2. Read the metadata file of every atomic (single-step) and compound (multi-step) capture.
    metas = []
    for kind in ("atomic", "compound"):
        for p in sorted((src / "datasets" / kind / "_metadata").glob("*.yaml")):
            metas.append((p, yaml.safe_load(p.read_text(encoding="utf-8"))))

    # Step 3. Rule part 1: Windows atomic captures with exactly one label, from parent techniques (families)
    # that have at least MIN_CAPTURES such captures. The count is taken before the exclusions, so dropping a
    # capture cannot change which families qualify.
    single = [(p, m) for p, m in metas
              if m.get("type") == "atomic" and "Windows" in (m.get("platform") or []) and len(labels_of(m)) == 1]
    parent_count = Counter(labels_of(m)[0].split(".")[0] for _, m in single)
    families = {k for k, v in parent_count.items() if v >= MIN_CAPTURES}
    chosen = [(p, m, labels_of(m)[0].split(".")[0]) for p, m in single
              if labels_of(m)[0].split(".")[0] in families]

    # Step 4. Rule part 2: the multi-step LSASS attacks, the only Windows compound captures. They are the
    # only data for the incident use case.
    chosen += [(p, m, "LSASS-compound") for p, m in metas
               if m.get("type") == "compound" and (m.get("title") or "").startswith("LSASS")]

    # Step 5. Drop the captures with a contradictory label.
    chosen = [c for c in chosen if c[1]["id"] not in EXCLUDED]

    raw = args.repo_root / "data/raw/otrf"
    lab = args.repo_root / "data/labels/otrf"
    (lab / "metadata").mkdir(parents=True, exist_ok=True)
    raw.mkdir(parents=True, exist_ok=True)

    # Step 6. Copy each selected file into the repository and record it twice: in the manifest (no labels:
    # capture, file, source address, size, checksum) and in the selection list (with family and labels, read
    # by the evaluation code only).
    manifest, selection = [], []
    for meta_path, m, family in sorted(chosen, key=lambda c: (c[2], c[1]["id"])):
        cid = m["id"]
        paths = host_paths(m)
        if not paths:
            raise SystemExit(f"{cid}: no host file")
        for rel in paths:
            f = src / rel
            if not f.is_file():
                raise SystemExit(f"{cid}: missing {rel}")
            # Copy the file unchanged, keeping the dataset's folder layout.
            data = f.read_bytes()
            dest = raw / rel.removeprefix("datasets/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)
            manifest.append({
                "capture_id": cid,
                "file": dest.relative_to(raw).as_posix(),
                "source_url": f"https://raw.githubusercontent.com/OTRF/Security-Datasets/{COMMIT}/{rel}",
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            })
        # Keep the capture's original metadata file beside the labels.
        shutil.copyfile(meta_path, lab / "metadata" / meta_path.name)
        selection.append({
            "capture_id": cid,
            "family": family,
            "type": m.get("type"),
            "labels": " ".join(labels_of(m)),
            "n_files": len(paths),
            "title": m.get("title"),
            "metadata_file": meta_path.name,
        })

    # Step 7. Write the two lists and print pooled counts.
    with open(raw / "MANIFEST.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(manifest[0]))
        w.writeheader()
        w.writerows(manifest)
    with open(lab / "SELECTION.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(selection[0]))
        w.writeheader()
        w.writerows(selection)

    print(f"families (>= {MIN_CAPTURES} single-label captures):",
          {k: parent_count[k] for k in sorted(families)})
    print("selected captures by family:", dict(Counter(s["family"] for s in selection)))
    print("captures:", len(selection), "files:", len(manifest),
          "bytes: %.1f MB" % (sum(r["bytes"] for r in manifest) / 1e6))


if __name__ == "__main__":
    main()
