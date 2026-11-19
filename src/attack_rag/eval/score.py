"""Workstream C: evaluation runner, scoring stage.

Scores a run's outputs.jsonl (written by eval/run.py) against the gold rows. Same rules for every arm
(D7, D12):

- D8: answers are resolved by eval/resolve.py. Headline with the exact-name fallback, sensitivity with IDs only.
- D23: advisory answers are scored on the candidate list; resolved items outside it are ignored and counted.
- D2: sub-technique level is the main result, technique level the second column.
- D24: published labels are the main key; the expanded key is a second column (proactive and incident).
- D3: mean over each capture's queries, then over captures, per use case; percentile bootstrap over
  captures; LSASS campaigns separate from single-technique captures.
- D25: incident results are also split by anchor type.
- D22: single-technique results can be shown without the name-specific captures.

This module takes gold rows as dictionaries and does not read files. The caller (scripts/score_run.py)
loads the gold file. Gold row fields used, as written by scripts/build_queries.py and read by
scripts/run_keyword_baseline.py: query_id, capture_id, use, is_campaign, candidates_true, labels,
labels_expanded.

Standard library only.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Collection, Iterable, Mapping, Sequence

from .metrics import bootstrap_ci, prf_subtechnique, prf_technique
from .resolve import Catalogue, resolve_answer

RESAMPLES, BOOTSTRAP_SEED, ALPHA = 2000, 5150, 0.05  # D18 item 5, used for every arm
COUNT_KEYS = ("kept_by_id", "mapped_from_revoked", "recovered_by_name", "dropped", "dropped_ambiguous",
              "mismatched", "off_list", "duplicates")
METRICS = ("sub", "tech", "sub_expanded", "sub_ids_only")
COLUMNS = (("single", "advisory"), ("single", "proactive"),
           ("LSASS", "advisory"), ("LSASS", "proactive"), ("LSASS", "incident"))


def key_of(row: Mapping) -> tuple[str, str]:
    return (row.get("set", ""), row["query_id"])


def check_coverage(outputs: Sequence[Mapping], gold: Sequence[Mapping]) -> dict:
    """Compare the answered questions with the gold rows for the split being scored."""
    out_keys = [key_of(o) for o in outputs]
    if len(set(out_keys)) != len(out_keys):
        raise ValueError("duplicate (set, query_id) in the outputs")
    gold_keys = [key_of(g) for g in gold]
    if len(set(gold_keys)) != len(gold_keys):
        raise ValueError("duplicate (set, query_id) in the gold rows")
    return {"gold": len(gold_keys), "answered": len(set(out_keys) & set(gold_keys)),
            "missing": len(set(gold_keys) - set(out_keys)),
            "unexpected": len(set(out_keys) - set(gold_keys))}


def score_outputs(outputs: Iterable[Mapping], gold: Iterable[Mapping], questions: Iterable[Mapping],
                  catalogue: Catalogue) -> list[dict]:
    """One scored row per answered gold question.

    Each row: set, query_id, capture_id, use, group ('single' or 'LSASS'), anchor_type, the P/R/F1 triples
    in METRICS, and the D8 item counts of the headline resolution. Gold questions with no output are left
    out; call check_coverage first and decide whether a partial run may be scored.
    """
    q_by = {key_of(q): q for q in questions}
    g_by = {key_of(g): g for g in gold}
    rows = []
    for o in outputs:
        k = key_of(o)
        if k not in g_by:
            continue
        g, q = g_by[k], q_by[k]
        if o["capture_id"] != g["capture_id"] or q["capture_id"] != g["capture_id"]:
            raise ValueError("output, question and gold disagree on the capture of a query")
        advisory = g["use"] == "advisory"
        candidates = q.get("candidates") if advisory else None
        if advisory and not candidates:
            raise ValueError("an advisory question has no candidate list")
        items = [tuple(pair) for pair in o["answer_items"]]
        head = resolve_answer(items, catalogue, candidates=candidates, name_fallback=True)
        ids_only = resolve_answer(items, catalogue, candidates=candidates, name_fallback=False)
        published = g["candidates_true"] if advisory else g["labels"]
        expanded = g["candidates_true"] if advisory else g["labels_expanded"]
        rows.append({
            "set": k[0], "query_id": k[1], "capture_id": g["capture_id"], "use": g["use"],
            "group": "LSASS" if g["is_campaign"] else "single",
            "anchor_type": q.get("anchor_type", ""),
            "sub": prf_subtechnique(head.ids, published),
            "tech": prf_technique(head.ids, published),
            "sub_expanded": prf_subtechnique(head.ids, expanded),
            "sub_ids_only": prf_subtechnique(ids_only.ids, published),
            "n_predicted": len(head.ids),
            "counts": head.counts(),
        })
    return rows


def aggregate(rows: Iterable[Mapping], metric: str = "sub", idx: int = 2,
              keep: Callable[[Mapping], bool] = lambda r: True) -> dict:
    """D3: mean over each capture's queries, then over captures, with a bootstrap over captures.

    idx picks precision (0), recall (1) or F1 (2). Returns mean, lo, hi, captures, queries.
    """
    by_cap: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if keep(r):
            by_cap[r["capture_id"]].append(r[metric][idx])
    vals = [sum(v) / len(v) for _, v in sorted(by_cap.items())]
    if not vals:
        return {"mean": None, "lo": None, "hi": None, "captures": 0, "queries": 0}
    lo, hi = bootstrap_ci(vals, resamples=RESAMPLES, seed=BOOTSTRAP_SEED, alpha=ALPHA)
    return {"mean": sum(vals) / len(vals), "lo": lo, "hi": hi, "captures": len(vals),
            "queries": sum(len(v) for v in by_cap.values())}


def sum_counts(rows: Iterable[Mapping]) -> dict[str, int]:
    """D8 reporting: item counts summed over rows, plus answers and empty answers."""
    total = {k: 0 for k in COUNT_KEYS}
    answers = empty = 0
    for r in rows:
        answers += 1
        empty += r["n_predicted"] == 0
        for k in COUNT_KEYS:
            total[k] += r["counts"][k]
    return {"answers": answers, "empty_answers": empty, **total}


VIEWS = (("F1 sub-technique (headline)", "sub", 2), ("precision", "sub", 0), ("recall", "sub", 1),
         ("F1 technique level (D2)", "tech", 2), ("F1 expanded key (D24)", "sub_expanded", 2),
         ("F1 IDs only (D8)", "sub_ids_only", 2))


def summarise(rows: Sequence[Mapping], named: Collection[str] = frozenset()) -> dict:
    """Pooled results for one question set. No capture IDs in the output.

    named: the name-specific captures (D22); adds the headline without them.
    """
    def cell(metric, idx, grp, use, extra=lambda r: True):
        return aggregate(rows, metric, idx, lambda r: r["group"] == grp and r["use"] == use and extra(r))

    views = {name: {f"{g} {u}": cell(metric, idx, g, u) for g, u in COLUMNS} for name, metric, idx in VIEWS}
    if named:
        views["F1 without name-specific captures (D22)"] = {
            f"{g} {u}": cell("sub", 2, g, u, lambda r: r["capture_id"] not in named) for g, u in COLUMNS}
    anchors = sorted({r["anchor_type"] for r in rows if r["use"] == "incident" and r["anchor_type"]})
    incident = {a: cell("sub", 2, "LSASS", "incident", lambda r, a=a: r["anchor_type"] == a) for a in anchors}
    counts = {f"{g} {u}": sum_counts(r for r in rows if r["group"] == g and r["use"] == u) for g, u in COLUMNS}
    return {"views": views, "incident_by_anchor_type": incident, "item_counts": counts,
            "bootstrap": {"resamples": RESAMPLES, "seed": BOOTSTRAP_SEED, "alpha": ALPHA}}


def fmt(cell: Mapping) -> str:
    if not cell["captures"]:
        return "-"
    return f"{cell['mean']:.2f} [{cell['lo']:.2f}, {cell['hi']:.2f}] c={cell['captures']} q={cell['queries']}"


def render(summary: Mapping, title: str) -> str:
    """Console table in the layout of scripts/run_keyword_baseline.py."""
    cols = [f"{g} {u}" for g, u in COLUMNS]
    lines = [title, f"{'view':<42}" + "".join(f"| {c:<32}" for c in cols)]
    for name, cells in summary["views"].items():
        lines.append(f"{name:<42}" + "".join(f"| {fmt(cells[c]):<32}" for c in cols))
    if summary["incident_by_anchor_type"]:
        lines.append("Incident F1 by anchor type (D25): " + "; ".join(
            f"{a} {fmt(c)}" for a, c in summary["incident_by_anchor_type"].items()))
    lines.append("Answer items (D8), per column: answers / empty; kept by ID (of which mapped from revoked), "
                 "recovered by name, dropped (of which ambiguous), mismatched, off-list, duplicates")
    for c in cols:
        n = summary["item_counts"][c]
        if n["answers"]:
            lines.append(f"  {c:<18} {n['answers']} / {n['empty_answers']}; {n['kept_by_id']} "
                         f"({n['mapped_from_revoked']}), {n['recovered_by_name']}, {n['dropped']} "
                         f"({n['dropped_ambiguous']}), {n['mismatched']}, {n['off_list']}, {n['duplicates']}")
    return "\n".join(lines)
