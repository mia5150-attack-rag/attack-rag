"""Role in the study: a check on the evaluation queries. It looks for query words that occur mainly in the
captures of one technique family, which would let a system tell families apart by background text. It names
families, so the query writer does not run it (D6).

Find query words concentrated in the captures of one technique family (batch-artifact check).

Prints, for each content word of the query wordings (main pool and check set) that occurs in the
selection's events, whether it is concentrated in one family: in at least 3 of that family's captures,
at least half of them, and at least twice the share of the other captures. Output names families, so
the query writer must not run it or read its output (D6); it is for cleaning and retrieval analysis.

Usage, from the repository root:  python scripts/family_vocab_check.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build_queries as bq

from attack_rag.eval.queries import content_words


def main() -> None:
    with open("data/eval/query_pool/v0002_pool.json", encoding="utf-8") as fh:
        texts = [q["final"] for q in json.load(fh)["queries"] if q["final"]]
    with open("data/eval/check_set/check_set_v1.json", encoding="utf-8") as fh:
        texts += [w["template"] for w in json.load(fh)["wordings"]]
    vocab = frozenset(set().union(*(content_words(t) for t in texts)))
    files: dict[str, list[str]] = {}
    with open(bq.RAW / "MANIFEST.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            files.setdefault(r["capture_id"], []).append(r["file"])
    with open(bq.LAB / "SELECTION.csv", encoding="utf-8") as fh:
        family = {r["capture_id"]: r["family"] for r in csv.DictReader(fh)}
    present: dict[str, set[str]] = {w: set() for w in vocab}
    for cid, f in files.items():
        word_events = bq.scope_of(f, vocab)[1]
        for w, k in word_events.items():
            if k:
                present[w].add(cid)
    n, size = len(files), Counter(family.values())
    rows = []
    for w, caps in sorted(present.items()):
        for fam, s in size.items():
            inside = sum(family[c] == fam for c in caps)
            share_in, share_out = inside / s, (len(caps) - inside) / (n - s)
            if inside >= 3 and share_in >= 0.5 and share_in >= 2 * share_out:
                rows.append((w, fam, inside, s, len(caps) - inside, n - s))
    print(f"vocabulary words: {len(vocab)}; in any capture: {sum(bool(c) for c in present.values())}; "
          f"concentrated in one family: {len({r[0] for r in rows})}")
    for w, fam, i, s, o, rest in rows:
        print(f"  {w}: {fam} {i}/{s}, other captures {o}/{rest}")


if __name__ == "__main__":
    main()
