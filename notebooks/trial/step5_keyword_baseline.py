"""Trial step 5: keyword baseline on one capture, scored with set precision, recall and F1.

Throwaway trial code (see README.md in this folder). Port what proves useful into
src/attack_rag/baseline/keyword.py later.

Method (provisional D18, see docs/DECISIONS.md):
  - One TF-IDF profile per active Windows technique, from its ATT&CK name and description
    (citations removed). IDF is fitted on the technique profiles only.
  - The capture is turned into text by joining every field value of every event.
  - Each technique is scored by cosine similarity with the capture text ("whole capture").
    A sensitivity variant scores each event separately and keeps the best ("best event").
  - Advisory queries rank only their candidates; proactive and incident queries rank all
    techniques. The baseline does not otherwise read the query.
  - The top k techniques are the prediction. Headline: whole capture, k = 3, per use case.
  - Ties are broken by technique ID so the output is deterministic.

Run from the repository root, with the package installed (pip install -e .):
    python notebooks/trial/step5_keyword_baseline.py
Uses only the standard library, PyYAML and attack_rag.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import yaml

from attack_rag.eval.metrics import set_prf

RAW = Path("data/raw")
EVENTS = RAW / "psh_lsass_memory_dump_comsvcs_2020-10-18T19500924.json"
METADATA = RAW / "SDWIN-201018195009.yaml"
ATTACK = RAW / "enterprise-attack-8543c5b.json"  # mitre/cti commit 8543c5b, see NOTES.md step 5
QUERIES = Path("notebooks/trial/queries.json")

HEADLINE = ("whole capture", 3)
KS = (1, 3, 5)

STOP = set("""a about above after again against all also an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have
having here how if in into is it its itself may might more most no nor not of off on once only or other
our out over own same should so some such than that the their them then there these they this those
through to too under until up upon use used uses using very was were what when where which while who
whom why will with within would you your""".split())


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z][a-z0-9_]{2,}", text.lower()) if t not in STOP]


def tfidf(tok_lists: list[list[str]], idf: dict[str, float]) -> list[dict[str, float]]:
    """Sublinear term frequency times IDF, L2-normalised. Terms outside the IDF vocabulary drop out."""
    vecs = []
    for toks in tok_lists:
        tf = Counter(t for t in toks if t in idf)
        v = {t: (1 + math.log(c)) * idf[t] for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs.append({t: x / norm for t, x in v.items()})
    return vecs


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0.0) for t, x in a.items())


def load_attack(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Active Windows techniques {id: profile text}, and revoked id -> replacement id."""
    bundle = json.loads(path.read_text(encoding="utf-8"))
    by_stix, profiles, revoked = {}, {}, {}
    for o in bundle["objects"]:
        if o.get("type") != "attack-pattern":
            continue
        tid = next(r["external_id"] for r in o["external_references"] if r.get("source_name") == "mitre-attack")
        by_stix[o["id"]] = tid
        if o.get("revoked") or o.get("x_mitre_deprecated") or "Windows" not in o.get("x_mitre_platforms", []):
            continue
        desc = re.sub(r"\(Citation:[^)]*\)", " ", o.get("description", ""))
        desc = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", desc)  # markdown links: keep the link text
        profiles[tid] = f"{o['name']}. {desc}"
    for o in bundle["objects"]:
        if o.get("type") == "relationship" and o.get("relationship_type") == "revoked-by":
            if o["source_ref"] in by_stix and o["target_ref"] in by_stix:
                revoked[by_stix[o["source_ref"]]] = by_stix[o["target_ref"]]
    return profiles, revoked


def load_label(path: Path, revoked: dict[str, str]) -> set[str]:
    meta = yaml.safe_load(path.read_text(encoding="utf-8"))
    label = set()
    for m in meta["attack_mappings"]:
        tid = m["technique"] + (f".{m['sub-technique']}" if m.get("sub-technique") else "")
        if tid in revoked:
            print(f"Label {tid} is revoked in this ATT&CK version, mapped to {revoked[tid]}")
            tid = revoked[tid]
        label.add(tid)
    return label


def main() -> None:
    print(f"ATT&CK bundle SHA-256: {hashlib.sha256(ATTACK.read_bytes()).hexdigest()}")
    profiles, revoked = load_attack(ATTACK)
    ids = sorted(profiles)
    gold = load_label(METADATA, revoked)
    queries = json.loads(QUERIES.read_text(encoding="utf-8"))["queries"]
    events = [json.loads(line) for line in EVENTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"{len(ids)} active Windows techniques, {len(events)} events, {len(queries)} queries, label {sorted(gold)}")

    prof_toks = [tokens(profiles[t]) for t in ids]
    df = Counter(t for toks in prof_toks for t in set(toks))
    n = len(ids)
    idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
    prof_vecs = tfidf(prof_toks, idf)

    event_toks = [tokens(" ".join(str(v) for v in e.values())) for e in events]
    whole = tfidf([[t for toks in event_toks for t in toks]], idf)[0]
    per_event = tfidf(event_toks, idf)

    scores = {
        "whole capture": {t: cosine(whole, v) for t, v in zip(ids, prof_vecs)},
        "best event": {t: max(cosine(e, v) for e in per_event) for t, v in zip(ids, prof_vecs)},
    }

    for variant, sc in scores.items():
        ranked = sorted(ids, key=lambda t: (-sc[t], t))
        ranks = ", ".join(f"{t} rank {ranked.index(t) + 1} of {len(ranked)}" for t in sorted(gold))
        print(f"\n[{variant}] {ranks}")
        print("  top 5: " + ", ".join(f"{t} {sc[t]:.3f}" for t in ranked[:5]))

    uses = ["Advisory", "Proactive review", "Incident"]
    print("\nMean set F1 per use case (macro over queries; P and R in brackets)")
    print(f"{'variant':<15}{'k':>3}  " + "".join(f"{u:<26}" for u in uses))
    results = {}
    for variant, sc in scores.items():
        for k in KS:
            row = {}
            for u in uses:
                prf = []
                for q in (q for q in queries if q["use"] == u):
                    pool = q["candidates"] or ids
                    pred = sorted(pool, key=lambda t: (-sc.get(t, 0.0), t))[:k]
                    prf.append(set_prf(pred, gold))
                row[u] = tuple(sum(x[i] for x in prf) / len(prf) for i in range(3)) + (len(prf),)
            results[(variant, k)] = row
            cells = "".join(f"{f'{r[2]:.2f} (P {r[0]:.2f}, R {r[1]:.2f}) n={r[3]}':<26}" for r in row.values())
            print(f"{variant:<15}{k:>3}  {cells}")

    head = results[HEADLINE]
    print(f"\nHeadline ({HEADLINE[0]}, k = {HEADLINE[1]}): " +
          ", ".join(f"{u} F1 {head[u][2]:.2f}" for u in uses))


if __name__ == "__main__":
    main()
