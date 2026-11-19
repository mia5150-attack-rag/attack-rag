"""Role in the study: part of building the evaluation queries (proposal Section 4, Table 1: "Queries never name
or describe techniques"). It applies the automatic filters that enforce this rule to the generated wordings
(D14).

Parse a raw query-pool table and run the automatic filters (QUERY_METHOD.md section 8).

The pool is capture-independent (placeholders only), so the filters here are the pool-level ones:
  forbidden terms   ATT&CK technique and sub-technique names, technique IDs, tactic names,
                    software names (4+ characters), and a short list of Windows components
  attck_bigrams     content-word bigrams shared with the ATT&CK name or description of any
                    technique labelled in the selection (data/labels/otrf/SELECTION.csv)
  placeholders      advisory: exactly one {candidates}; incident: exactly one {anchor};
                    every query scopes with {host} or {time_window}; no unknown placeholders
  technique_word    "technique" in a proactive or incident query (prompt v0002 rule)
  length            word count (a placeholder counts as one word) against the stated length
Event-word overlap needs filled slots and runs when queries are instantiated per capture.

Usage, from the repository root:
  python scripts/check_query_pool.py data/eval/query_pool/v0002_raw.md <enterprise-attack.json> <out.json>
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

PLACEHOLDERS = {"{host}", "{time_window}", "{log_sources}", "{candidates}", "{anchor}"}
WINDOWS_COMPONENTS = [
    "lsass", "rundll32", "powershell", "wmi", "wmic", "dcom", "winrm", "smb", "psexec", "mimikatz",
    "registry", "service", "scheduled task", "dll", "comsvcs", "sam", "ntds", "kerberos", "mshta",
    "regsvr32", "event log", "sysmon", "domain controller",
]
STOP = set("""a an the of to in on for and or by with from as at is are be this that these those it its into via
using use used can may which what when where who how any all each other their there than then also such not no
one two more most some only""".split())


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def bigrams(text: str) -> set[tuple[str, str]]:
    w = [x for x in words(text) if x not in STOP and len(x) > 2]
    return set(zip(w, w[1:]))


def parse_table(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or line.startswith("|---") or line.startswith("| ID"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 6:
            raise ValueError(f"unexpected row: {line}")
        rows.append(dict(zip(["id", "use", "qtype", "anchor", "length", "template"], cells)))
    return rows


def main() -> None:
    raw, attack_path, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    bundle = json.loads(attack_path.read_text(encoding="utf-8"))
    objs = bundle["objects"]
    techniques = [o for o in objs if o.get("type") == "attack-pattern"
                  and not o.get("revoked") and not o.get("x_mitre_deprecated")]
    ext_id = {o["id"]: next(r["external_id"] for r in o["external_references"]
                            if r.get("source_name") == "mitre-attack") for o in techniques}
    names = {o["name"].lower() for o in techniques}
    tactics = {o["name"].lower() for o in objs if o.get("type") == "x-mitre-tactic"}
    software = {o["name"].lower() for o in objs if o.get("type") in ("malware", "tool")
                and not o.get("revoked") and len(o["name"]) >= 4}

    labelled = set()
    with open("data/labels/otrf/SELECTION.csv", newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            labelled.update(r["labels"].split())
    label_bigrams = set()
    for o in techniques:
        if ext_id[o["id"]] in labelled:
            label_bigrams |= bigrams(o["name"] + " " + re.sub(r"\(Citation:[^)]*\)", "", o.get("description", "")))

    def contains(text: str, phrase: str) -> bool:
        return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text) is not None

    rows = parse_table(raw)
    for r in rows:
        t = r["template"]
        low = re.sub(r"\{[a-z_]+\}", " ", t.lower())
        found = sorted({p for p in names | tactics | software | set(WINDOWS_COMPONENTS) if contains(low, p)})
        found += re.findall(r"\bT\d{4}(?:\.\d{3})?\b", t)
        ph = re.findall(r"\{[a-z_]+\}", t)
        problems = []
        if set(ph) - PLACEHOLDERS:
            problems.append(f"unknown placeholder {sorted(set(ph) - PLACEHOLDERS)}")
        if r["use"] == "advisory" and ph.count("{candidates}") != 1:
            problems.append("advisory needs exactly one {candidates}")
        if r["use"] != "advisory" and "{candidates}" in ph:
            problems.append("{candidates} outside advisory")
        if r["use"] == "incident" and ph.count("{anchor}") != 1:
            problems.append("incident needs exactly one {anchor}")
        if r["use"] != "incident" and "{anchor}" in ph:
            problems.append("{anchor} outside incident")
        if "{host}" not in ph and "{time_window}" not in ph:
            problems.append("no {host} or {time_window} scope")
        n = len(re.sub(r"\{[a-z_]+\}", "X", t).split())
        expected = "short" if n < 10 else "long" if n > 25 else "medium"
        r["check"] = {
            "forbidden": found,
            "attck_bigrams": sorted(" ".join(b) for b in bigrams(low) & label_bigrams),
            "placeholder_problems": problems,
            "technique_word": r["use"] != "advisory" and "technique" in t.lower(),
            "words": n,
            "length_matches": expected == r["length"],
        }
        r["review"] = {"decision": "", "edited": "", "reason": ""}

    meta = {
        "generator": "ChatGPT, model GPT-6.1 Sol Medium",
        "generated": "2026-10-11",
        "run_by": "Michel",
        "prompt": "prompts/query_generation/v0002.md",
        "prompt_sha256": hashlib.sha256(Path("prompts/query_generation/v0002.md").read_bytes()).hexdigest(),
        "raw_output": str(raw),
        "raw_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
        "attack_source": "mitre/cti commit 8543c5b",
        "attack_sha256": hashlib.sha256(attack_path.read_bytes()).hexdigest(),
        "status": "Filters run; human review pending.",
    }
    out.write_text(json.dumps({"meta": meta, "queries": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    flagged = [r["id"] for r in rows if r["check"]["forbidden"] or r["check"]["attck_bigrams"]
               or r["check"]["placeholder_problems"] or r["check"]["technique_word"]]
    print(f"{len(rows)} queries; by use:",
          {u: sum(r['use'] == u for r in rows) for u in ('advisory', 'proactive', 'incident')})
    print("flagged by filters:", flagged or "none")
    for r in rows:
        c = r["check"]
        if c["forbidden"] or c["attck_bigrams"] or c["placeholder_problems"] or c["technique_word"]:
            print(" ", r["id"], {k: v for k, v in c.items() if v and k not in ("words", "length_matches")})
    print("length label mismatches:", [(r["id"], r["length"], r["check"]["words"]) for r in rows
                                       if not r["check"]["length_matches"]])


if __name__ == "__main__":
    main()
