"""Role in the study: runs the keyword baseline, the condition that uses no language model, and scores it (proposal
Section 4; report Sections 3.2 and 4.2, and Appendix D; D18). It produced the baseline numbers reported for the test
captures.

Run the keyword baseline (D18) on one split of the frozen query sets and print pooled results.

Method fixed in docs/DECISIONS.md D18 before any full-selection run. Scoring: D1 set P/R/F1 per (query,
capture); D2 sub-technique main, technique second; D3 macro by capture with a bootstrap over captures,
LSASS campaigns separate; D23 advisory scored on its candidate list; D24 published and expanded keys;
D22 single-technique results also shown without the name-specific captures.

Inputs: cleaned events in data/processed/otrf/<capture_id>.jsonl (run scripts/clean_otrf_data.py first),
the split (data/eval/splits/split_v1.csv), the frozen queries and gold, and the ATT&CK bundle at mitre/cti
8543c5b (downloaded to data/raw/ if missing, SHA-256 checked).
Outputs: per-query predictions and a manifest under runs/keyword/ (git-ignored). The console shows pooled
numbers only, no capture IDs. The query writer does not open the predictions file.

Usage, from the repository root:
  python scripts/run_keyword_baseline.py --split dev
  python scripts/run_keyword_baseline.py --split test --allow-test     # once, after the dev check
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from attack_rag.baseline.keyword import BEST, WHOLE, KeywordIndex, load_attack, predict
from attack_rag.eval.metrics import bootstrap_ci, chance_f1, prf_subtechnique, prf_technique

# Inputs: the ATT&CK file at the pinned version (with its checksum), the cleaned events, the answer-key
# folder and the split.
ATTACK = Path("data/raw/enterprise-attack-8543c5b.json")
ATTACK_URL = "https://raw.githubusercontent.com/mitre/cti/8543c5b/enterprise-attack/enterprise-attack.json"
ATTACK_SHA = "f7eaf37fe53b50404084fe1fe67237278f7317e61c11ad550295722d13ede259"
PROCESSED = Path("data/processed/otrf")
LAB = Path("data/labels/otrf")
SPLIT = Path("data/eval/splits/split_v1.csv")
# The two query sets: the generated main set and the hand-written check set.
SETS = ("v0002", "check_v1")
# The settings fixed in D18: how the capture is turned into text, and how many techniques are returned (k).
# The first entry is the headline; the others are the declared sensitivity rows.
VARIANTS = [(WHOLE, 3), (WHOLE, 1), (WHOLE, 5), (BEST, 1), (BEST, 3), (BEST, 5)]  # first is the headline
# The five reporting columns: single-technique captures and LSASS campaigns, by use case (D3).
COLUMNS = [("single", "advisory"), ("single", "proactive"),
           ("LSASS", "advisory"), ("LSASS", "proactive"), ("LSASS", "incident")]


def sha256(path: Path) -> str:
    """The SHA-256 checksum of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def jsonl(path: Path) -> list[dict]:
    """Read a file that holds one JSON record per line."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def ensure_attack() -> None:
    """Download the ATT&CK file if it is missing, and stop if it does not match the pinned checksum."""
    if not ATTACK.exists():
        print("downloading ATT&CK 8543c5b ...")
        ATTACK.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(ATTACK_URL, ATTACK)
    if sha256(ATTACK) != ATTACK_SHA:
        sys.exit(f"{ATTACK} does not match the pinned SHA-256; delete it and rerun to download again.")


def events(capture_id: str):
    """Yield the cleaned events of one capture. The envelope around each event (keys, source paths) is left
    out, so only event content is matched (D4).
    """
    path = PROCESSED / f"{capture_id}.jsonl"
    if not path.exists():
        sys.exit(f"cleaned events missing for a {path.parent} capture; run: python scripts/clean_otrf_data.py")
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)["event"]


def git_state() -> tuple[str, bool]:
    """The current code commit, and whether tracked files have uncommitted changes."""
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"],
                                    capture_output=True, text=True).stdout.strip())
        return commit, dirty
    except OSError:
        return "unknown", True


def score_row(g: dict, pred: list[str]) -> dict:
    """The scores of one answer to one query-capture pair, at both match levels and against both answer keys.

    Advisory queries are scored on the true candidates of their list (D23). Proactive and incident queries
    are scored against the published labels and against the expanded key (D24).
    """
    if g["use"] == "advisory":  # D23: scored on the candidate list; the decoy check removes present extras
        published = expanded = g["candidates_true"]
    else:
        published, expanded = g["labels"], g["labels_expanded"]
    return {"sub": prf_subtechnique(pred, published), "tech": prf_technique(pred, published),
            "sub_expanded": prf_subtechnique(pred, expanded)}


def aggregate(rows: list[dict], metric: str, idx: int, keep=lambda r: True) -> tuple[float, float, float, int, int]:
    """Average the way D3 prescribes: the mean over each capture's queries, then the mean over captures, with a
    bootstrap interval over captures.

    `idx` picks precision (0), recall (1) or F1 (2). Returns mean, interval ends, number of captures and
    number of queries.
    """
    by_cap = defaultdict(list)
    for r in rows:
        if keep(r):
            by_cap[r["capture_id"]].append(r[metric][idx])
    vals = [sum(v) / len(v) for _, v in sorted(by_cap.items())]
    if not vals:
        return float("nan"), float("nan"), float("nan"), 0, 0
    lo, hi = bootstrap_ci(vals)
    return sum(vals) / len(vals), lo, hi, len(vals), sum(len(v) for v in by_cap.values())


def fmt(m, lo, hi, n_cap, n_q) -> str:
    """One table cell as text: mean [interval] c=captures q=queries."""
    if n_cap == 0:
        return "-"
    return f"{m:.2f} [{lo:.2f}, {hi:.2f}] c={n_cap} q={n_q}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--allow-test", action="store_true", help="required for --split test (D5: run test once)")
    a = ap.parse_args()
    # Guard (D5, D18): the test captures are scored only on explicit request, after the development check.
    if a.split == "test" and not a.allow_test:
        sys.exit("test split refused without --allow-test (D5, D18: one dev check first, then test once)")

    # Step 1. Load ATT&CK and build the technique profiles.
    ensure_attack()
    profiles, _ = load_attack(ATTACK)
    index = KeywordIndex(profiles)
    # Step 2. Load the split, the list of name-specific captures (D22), the queries and the answer keys for
    # this split.
    split = {r["capture_id"]: r["split"] for r in csv.DictReader(open(SPLIT, encoding="utf-8"))}
    named = {r["capture_id"] for r in csv.DictReader(open(LAB / "name_specific_captures.csv", encoding="utf-8"))}
    data = {}
    for s in SETS:
        qs = {q["query_id"]: q for q in jsonl(Path("data/eval/queries") / f"{s}_queries.jsonl")}
        gold = [g for g in jsonl(LAB / f"{s}_query_gold.jsonl") if split[g["capture_id"]] == a.split]
        data[s] = (qs, gold)
    captures = sorted({g["capture_id"] for _, gold in data.values() for g in gold})
    print(f"split {a.split}: {len(captures)} captures; {len(index.ids)} profiled techniques")

    # Step 3. Score every technique for every capture. This is the baseline's whole computation; it does not
    # depend on the queries.
    t0 = time.time()
    scores = {}
    for i, cid in enumerate(captures, 1):
        scores[cid] = index.score_capture(events(cid))
        print(f"  scored {i}/{len(captures)}", end="\r", flush=True)
    print(f"  scored {len(captures)} captures in {time.time() - t0:.0f} s")

    # Step 4. For every query and every setting, take the top k techniques from the query's pool and score
    # them.
    rows = {s: {v: [] for v in VARIANTS} for s in SETS}
    preds_out = []
    for s, (qs, gold) in data.items():
        for g in gold:
            q = qs[g["query_id"]]
            # The pool is the candidate list on advisory queries and all profiled techniques otherwise.
            pool = q.get("candidates") or index.ids
            for variant, k in VARIANTS:
                pred = predict(scores[g["capture_id"]][variant], pool, k)
                true = g["candidates_true"] if g["use"] == "advisory" else g["labels"]
                c = chance_f1(len(pool), len(true), k)
                rows[s][(variant, k)].append({"capture_id": g["capture_id"], "use": g["use"],
                                              "group": "LSASS" if g["is_campaign"] else "single",
                                              "chance": (c, c, c), **score_row(g, pred)})
                preds_out.append({"set": s, "query_id": g["query_id"], "capture_id": g["capture_id"],
                                  "variant": variant, "k": k, "predicted": pred})

    def col(rs, grp, use, metric="sub", idx=2, extra=lambda r: True):
        """One table cell: the aggregate for one capture group and use case."""
        return aggregate(rs, metric, idx, lambda r: r["group"] == grp and r["use"] == use and extra(r))

    # Step 5. Print the pooled tables. No capture ID is printed.
    header = "".join(f"| {g + ' ' + u:<32}" for g, u in COLUMNS)
    print("\nMain set (v0002), F1 at sub-technique level, published labels (D2, D24). "
          "Mean by capture [95% bootstrap over captures]; c = captures, q = queries; * headline")
    print(f"{'variant':<24}{header}")
    for v in VARIANTS:
        tag = " *" if v == VARIANTS[0] else ""
        print(f"{v[0] + ' k=' + str(v[1]) + tag:<24}" + "".join(f"| {fmt(*col(rows['v0002'][v], g, u)):<32}"
                                                             for g, u in COLUMNS))

    head = rows["v0002"][VARIANTS[0]]
    print(f"\nHeadline ({VARIANTS[0][0]}, k={VARIANTS[0][1]}), main set, other views")
    print(f"{'view':<24}{header}")
    views = [("precision", "sub", 0, lambda r: True), ("recall", "sub", 1, lambda r: True),
             ("F1 technique lvl", "tech", 2, lambda r: True),
             ("F1 expanded key", "sub_expanded", 2, lambda r: True),
             ("F1 no name-spec.", "sub", 2, lambda r: r["capture_id"] not in named),
             ("F1 random k=3", "chance", 2, lambda r: True)]
    for name, metric, idx, extra in views:
        print(f"{name:<24}" + "".join(f"| {fmt(*col(head, g, u, metric, idx, extra)):<32}" for g, u in COLUMNS))

    if a.split == "test":  # D5: the check set is scored on test captures only
        print("\nCheck set (check_v1), headline variant, F1 sub-technique, published labels")
        print(f"{'':<24}" + "".join(f"| {fmt(*col(rows['check_v1'][VARIANTS[0]], g, u)):<32}" for g, u in COLUMNS))

    # Step 6. Save the predictions and a manifest that ties them to the code, the data files and the
    # settings.
    commit, dirty = git_state()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path("runs/keyword") / f"{a.split}-{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "predictions.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(p) + "\n" for p in preds_out)
    manifest = {"system": "keyword", "decision": "D18", "split": a.split, "commit": commit, "git_dirty": dirty,
                "attack_sha256": ATTACK_SHA, "split_sha256": sha256(SPLIT),
                "query_files_sha256": {s: sha256(Path("data/eval/queries") / f"{s}_queries.jsonl") for s in SETS},
                "variants": VARIANTS, "bootstrap": {"resamples": 2000, "seed": 5150, "alpha": 0.05},
                "python": platform.python_version(), "platform": platform.platform(), "utc": stamp}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nwrote {out} (commit {commit[:7]}, git_dirty {dirty}); do not open predictions.jsonl")


if __name__ == "__main__":
    main()
