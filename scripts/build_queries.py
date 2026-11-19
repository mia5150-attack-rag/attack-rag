"""Role in the study: builds and freezes the evaluation queries (proposal Section 4, Table 1 "Queries"; report
Section 3.3). It fills the frozen wordings for each capture and writes the queries and their answer keys to
separate files.

Build the evaluation query sets: the main set from the frozen pool (D30) and the hand-written
check set on its capture sample (D33), with the event-word overlap filter (QUERY_METHOD.md section 8).

Writes, per set, questions to data/eval/queries/ and answers to data/labels/otrf/:
  v0002_queries.jsonl, v0002_query_gold.jsonl        main set
  check_v1_queries.jsonl, check_v1_query_gold.jsonl  check set
  data/labels/otrf/<set>_event_overlap.jsonl         overlap words per query, with event counts
then prints pooled checks and, per wording, the overlap words confined to few captures.
The query writer must not open any output file: the filled advisory lists reveal which techniques
the decoy check struck out, and the overlap file describes capture contents (D6, D25).

Usage, from the repository root:  python scripts/build_queries.py [--seed 42] [--max-share 0.333] [--dry-run]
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

from attack_rag.eval.queries import (
    CaptureInputs,
    Wording,
    build,
    build_check_set,
    content_words,
    event_overlap,
    event_words,
)

# Inputs: the raw capture archives (for each capture's host, time window and log sources) and the answer-key
# folder.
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
    """Read a time written as text, or return None."""
    if not isinstance(v, str):
        return None
    s = v.strip().replace("T", " ").rstrip("Z")
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s[:26], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def scope_of(files, vocab=frozenset()):
    """Hosts, UTC time window and main log sources of one capture, from its raw events.

    Also counts, for each word in vocab (the wordings' content words), how many events contain it.
    Returns (scope, word_events, n_events).
    """
    hosts, chans, times, n = Counter(), Counter(), [], 0
    word_events = Counter()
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
                    if vocab:
                        word_events.update(event_words(e) & vocab)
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
    return {"host": host, "time_window": window, "log_sources": logs}, word_events, n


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
    ap.add_argument("--check-version", default="check_v1")
    ap.add_argument("--max-share", type=float, default=1 / 3,
                    help="flag an overlap word when it occurs in at most this share of the selection's captures")
    ap.add_argument("--dry-run", action="store_true", help="build and check, write nothing")
    a = ap.parse_args()

    # Step 1. Load the frozen pool of wordings and the decoy pool.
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
    with open("data/eval/check_set/check_set_v1.json", encoding="utf-8") as fh:
        check = json.load(fh)
    # Step 2. Load the hand-written wordings of the check set.
    check_wordings = [Wording(w["id"], w["use"], w["qtype"], w["anchor"] or "", w["template"], "hand-written")
                      for w in check["wordings"]]
    with open(LAB / "check_set_sample.csv", encoding="utf-8") as fh:
        sample = [r["capture_id"] for r in csv.DictReader(fh)]
    vocab = frozenset(set().union(*(content_words(w.text) for w in wordings + check_wordings)))
    # Step 3. Load technique names, the decoy exclusions per capture, the incident anchors and the list of
    # files.
    names = {r["technique_id"]: r["name"] for r in csv.DictReader(open(LAB / "attack_names.csv", encoding="utf-8"))}
    excl = {r["capture_id"]: r for r in csv.DictReader(open(LAB / "decoy_exclusions.csv", encoding="utf-8"))}
    anchors = {}
    for r in csv.DictReader(open(LAB / "incident_anchors.csv", encoding="utf-8")):
        anchors.setdefault(r["capture_id"], {})[r["anchor_type"]] = render_anchor(r["anchor_type"], r["value"])
    files = {}
    for r in csv.DictReader(open(RAW / "MANIFEST.csv", encoding="utf-8")):
        files.setdefault(r["capture_id"], []).append(r["file"])

    caps, counts = [], {}
    # Step 4. For each selected capture, gather what the builder needs (labels, scope, eligible decoys,
    # anchors), then build the main set and the check set.
    for r in csv.DictReader(open(LAB / "SELECTION.csv", encoding="utf-8")):
        cid = r["capture_id"]
        scope, word_events, n_events = scope_of(files[cid], vocab)
        counts[cid] = (word_events, n_events)
        labels = frozenset(legacy.get(t, t) for t in r["labels"].split())
        ex = set(excl[cid]["excluded"].split())
        eligible = tuple(t for t in sorted(pool_ids) if t not in labels and t not in ex)
        caps.append(CaptureInputs(cid, r["family"], r["family"] == "LSASS-compound", labels, scope,
                                  eligible, frozenset(excl[cid]["present"].split()) - labels, anchors.get(cid, {})))

    queries, gold = build(caps, wordings, pool_ids, family_of, names, a.seed)
    cq, cg = build_check_set(caps, sample, check_wordings, queries, names, a.seed)
    # Step 5. Run the event-word overlap filter on both sets.
    by_id = {c.capture_id: c for c in caps}
    capture_df = Counter(w for we, _ in counts.values() for w, k in we.items() if k > 0)
    main_overlap = overlaps(queries, by_id, counts, names, capture_df)
    check_overlap = overlaps(cq, by_id, counts, names, capture_df)
    # Step 6. Write the queries and the answer keys to their separate folders (skipped on a dry run).
    qdir = Path("data/eval/queries")
    meta = {"version": a.version, "seed": a.seed, "pool": "data/eval/query_pool/v0002_pool.json"}
    cmeta = {"version": a.check_version, "seed": a.seed, "wordings": "data/eval/check_set/check_set_v1.json",
             "sample": str(LAB / "check_set_sample.csv")}
    if not a.dry_run:
        qdir.mkdir(parents=True, exist_ok=True)
        for ver, m, qs, gs, ov in ((a.version, meta, queries, gold, main_overlap),
                                   (a.check_version, cmeta, cq, cg, check_overlap)):
            write_jsonl(qdir / f"{ver}_queries.jsonl", ({**q, "build": m} for q in qs))
            write_jsonl(LAB / f"{ver}_query_gold.jsonl", gs)
            write_jsonl(LAB / f"{ver}_event_overlap.jsonl", ov)

    # Step 7. Print pooled checks only: counts per use case and wording, sizes of candidate lists, position
    # of the true technique, and any technique ID found outside a candidate list.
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

    print("\ncheck set:", len(cq), dict(Counter(q["use"] for q in cq)),
          "| captures", len({q["capture_id"] for q in cq}))
    print("  uses per wording:", dict(sorted(Counter(q["wording_id"] for q in cq).items())))
    print("  anchor types:", dict(Counter(q["anchor_type"] for q in cq if q["use"] == "incident")))
    print("  unfilled placeholders:", sum("{" in q["text"] for q in cq))

    for label, ov in (("main set", main_overlap), ("check set", check_overlap)):
        summarize_overlap(label, ov, a.max_share, len(caps))


def overlaps(queries, by_id, counts, names, capture_df):
    """Event-word overlap per query. Slot values (scope, anchor, candidate list) are exempt."""
    out = []
    for q in queries:
        c = by_id[q["capture_id"]]
        slot = " ".join(c.scope.values())
        if q["anchor_type"]:
            slot += " " + c.anchors[q["anchor_type"]]
        if q.get("candidates"):
            slot += " " + " ".join(f"{t} {names[t]}" for t in q["candidates"])
        word_events, n_events = counts[q["capture_id"]]
        hits = event_overlap(q["text"], slot, word_events, n_events)
        out.append({"query_id": q["query_id"], "wording_id": q["wording_id"], "n_events": n_events,
                    "overlap": [{"word": w, "events": k, "fraction": round(f, 6), "captures_with_word": capture_df[w]}
                                for w, k, f in hits]})
    return out


def summarize_overlap(label, ov, max_share, n_captures):
    """Pooled view: per wording, overlap words confined to few captures (count of captures). No capture IDs.

    A word that occurs in most captures' events is background vocabulary (log text, PowerShell, field
    names) and cannot steer a system towards one capture's evidence. A word confined to a minority of
    captures can, so it is flagged for review. Threshold fixed at one third of the selection (22 of 66),
    above the largest family (17 captures), before the flagged words were seen.
    """
    limit = max_share * n_captures
    uses = Counter(o["wording_id"] for o in ov)
    any_hit = Counter(h["word"] for o in ov for h in o["overlap"])
    flagged = {}
    for o in ov:
        for h in o["overlap"]:
            if h["captures_with_word"] <= limit:
                flagged.setdefault(o["wording_id"], Counter())[h["word"]] += 1
    print(f"\n{label}: event-word overlap; flag words found in at most {limit:.0f} of {n_captures} captures")
    print(f"  queries with any overlap word: {sum(bool(o['overlap']) for o in ov)} of {len(ov)}; "
          f"distinct overlap words: {len(any_hit)}")
    print(f"  queries with a flagged word: "
          f"{sum(any(h['captures_with_word'] <= limit for h in o['overlap']) for o in ov)} of {len(ov)}")
    for wid in sorted(flagged):
        words_ = ", ".join(f"{w} ({k}/{uses[wid]})" for w, k in sorted(flagged[wid].items()))
        print(f"  {wid}: {words_}")


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


if __name__ == "__main__":
    main()
