"""Build the evaluation query set from the frozen pool (src/attack_rag/eval/queries.py).

Writes data/eval/queries/v0002_queries.jsonl (questions) and data/labels/otrf/v0002_query_gold.jsonl
(answers), then prints pooled checks only. The query writer must not open either output: the
filled advisory lists reveal which techniques the decoy check struck out (D6, D25).

Usage, from the repository root:  python scripts/build_queries.py [--seed 42]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from attack_rag.eval.queries import CaptureInputs, Wording, build

RAW = Path("data/raw/otrf")
LAB = Path("data/labels/otrf")
SOURCE_NAMES = [  # (channel, display name), in display order; shown when >= 0.5% of events
    ("microsoft-windows-sysmon/operational", "Sysmon"),
    ("security", "Windows Security"),
    ("microsoft-windows-powershell/operational", "PowerShell"),
    ("windows powershell", "PowerShell"),
    ("system", "Windows System"),
    ("microsoft-windows-wmi-activity/operational", "WMI Activity"),
]


def parse_ts(v):
    if not isinstance(v, str):
        return None
    s = v.strip().replace("T", " ").rstrip("Z")
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[:26], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def scope_of(files):
    """Hosts, UTC time window and main log sources of one capture, from its raw events."""
    hosts, chans, times, n = Counter(), Counter(), [], 0
    for f in files:
        with zipfile.ZipFile(RAW / f) as z:
            for m in z.infolist():
                for line in z.read(m).decode("utf-8-sig", errors="replace").splitlines():
                    try:
                        e = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(e, dict):
                        continue
                    n += 1
                    h = (e.get("Hostname") or "").split(".")[0]
                    if h:
                        hosts[h.upper()] += 1
                    chans[(e.get("Channel") or "").lower()] += 1
                    t = parse_ts(e.get("@timestamp")) or parse_ts(e.get("UtcTime"))
                    if t:
                        times.append(t)
    hl = sorted(hosts)
    host = hl[0] if len(hl) == 1 else ", ".join(hl[:-1]) + " and " + hl[-1]
    times.sort()
    a, b = times[0], times[-1]
    if a.date() == b.date():
        window = f"{a.day} {a:%B %Y}, {a:%H:%M} to {b:%H:%M} UTC"
    else:
        window = f"{a.day} {a:%B %Y} {a:%H:%M} to {b.day} {b:%B %Y} {b:%H:%M} UTC"
    shown = []
    for ch, name in SOURCE_NAMES:
        if chans.get(ch, 0) >= 0.005 * n and name not in shown:
            shown.append(name)
    logs = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]
    return {"host": host, "time_window": window, "log_sources": logs}


def render_anchor(kind, value):
    if kind == "user":
        return value.split("\\")[-1]
    if kind == "process":
        return f"process ID {int(str(value).strip())}"
    t = parse_ts(value)
    return f"{t:%H:%M:%S} UTC" if t else value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--version", default="v0002")
    ap.add_argument("--dry-run", action="store_true", help="build and check, write nothing")
    a = ap.parse_args()

    pool = json.load(open("data/eval/query_pool/v0002_pool.json", encoding="utf-8"))
    wordings = [Wording(q["id"], q["use"], q["qtype"], q["anchor"] or "", q["final"], q["final_length"])
                for q in pool["queries"] if q["final"]]
    poolrows = list(csv.DictReader(open(LAB / "decoy_pool.csv", newline="", encoding="utf-8")))
    pool_ids = {r["technique_id"] for r in poolrows}
    legacy = {r["label_id_in_dataset"]: r["technique_id"] for r in poolrows}
    legacy.setdefault("T1562", "T1685")
    family_of = {r["technique_id"]: r["family"] for r in poolrows}
    for pid in {t.split(".")[0] for t in pool_ids}:
        fams = {family_of[t] for t in pool_ids if t.split(".")[0] == pid}
        if len(fams) == 1:
            family_of.setdefault(pid, fams.pop())
    names = {r["technique_id"]: r["name"] for r in csv.DictReader(open(LAB / "attack_names.csv", encoding="utf-8"))}
    excl = {r["capture_id"]: r for r in csv.DictReader(open(LAB / "decoy_exclusions.csv", encoding="utf-8"))}
    anchors = {}
    for r in csv.DictReader(open(LAB / "incident_anchors.csv", encoding="utf-8")):
        anchors.setdefault(r["capture_id"], {})[r["anchor_type"]] = render_anchor(r["anchor_type"], r["value"])
    files = {}
    for r in csv.DictReader(open(RAW / "MANIFEST.csv", encoding="utf-8")):
        files.setdefault(r["capture_id"], []).append(r["file"])

    caps = []
    for r in csv.DictReader(open(LAB / "SELECTION.csv", encoding="utf-8")):
        cid = r["capture_id"]
        labels = frozenset(legacy.get(t, t) for t in r["labels"].split())
        ex = set(excl[cid]["excluded"].split())
        eligible = tuple(t for t in sorted(pool_ids) if t not in labels and t not in ex)
        caps.append(CaptureInputs(cid, r["family"], r["family"] == "LSASS-compound", labels, scope_of(files[cid]),
                                  eligible, frozenset(excl[cid]["present"].split()) - labels, anchors.get(cid, {})))

    queries, gold = build(caps, wordings, pool_ids, family_of, names, a.seed)
    qdir = Path("data/eval/queries")
    meta = {"version": a.version, "seed": a.seed, "pool": "data/eval/query_pool/v0002_pool.json"}
    if not a.dry_run:
        qdir.mkdir(parents=True, exist_ok=True)
        with open(qdir / f"{a.version}_queries.jsonl", "w", encoding="utf-8") as f:
            for q in queries:
                f.write(json.dumps({**q, "build": meta}, ensure_ascii=False) + "\n")
        with open(LAB / f"{a.version}_query_gold.jsonl", "w", encoding="utf-8") as f:
            for g in gold:
                f.write(json.dumps(g, ensure_ascii=False) + "\n")

    # Pooled checks only.
    print("queries:", len(queries), dict(Counter(q["use"] for q in queries)))
    use_counts = Counter((q["use"], q["wording_id"]) for q in queries)
    for use in ("advisory", "proactive", "incident"):
        c = [v for (u, _), v in use_counts.items() if u == use]
        print(f"  {use}: wordings used {len(c)}, uses per wording min {min(c)} max {max(c)}")
    print("lengths:", dict(Counter(q["length"] for q in queries)))
    print("anchor types:", dict(Counter(q["anchor_type"] for q in queries if q["use"] == "incident")))
    adv = [(q, g) for q, g in zip(queries, gold) if q["use"] == "advisory"]
    sizes = [len(q["candidates"]) for q, _ in adv]
    decoys = [len(q["candidates"]) - len(g["candidates_true"]) for q, g in adv]
    print(f"advisory candidates per query: min {min(sizes)} median {statistics.median(sizes)} max {max(sizes)}; "
          f"decoys min {min(decoys)} max {max(decoys)}")
    first_true = sum(q["candidates"][0] in g["candidates_true"] for q, g in adv)
    exp_first = sum(len(g["candidates_true"]) / len(q["candidates"]) for q, g in adv)
    print(f"true technique listed first: {first_true} of {len(adv)} (expected by chance about {exp_first:.0f})")
    nm = sum(any(family_of.get(t) in {family_of.get(x) for x in g['candidates_true']} for t in set(q['candidates']) - set(g['candidates_true'])) for q, g in adv)
    print(f"advisory queries with a same-family near-miss: {nm} of {len(adv)}")
    leaks = 0
    idre = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
    for q in queries:
        text = q["text"]
        if q["use"] == "advisory":
            for t in q["candidates"]:
                text = text.replace(f"{t} ({names[t]})", "")
        leaks += bool(idre.search(text))
    print("technique IDs outside candidate lists:", leaks)
    print("unfilled placeholders:", sum("{" in q["text"] for q in queries))
    print("expanded key adds techniques to", sum(g["labels_expanded"] != g["labels"] for g in gold) // 1,
          "query-capture pairs")


if __name__ == "__main__":
    main()
