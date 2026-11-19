"""Comparing two scored runs: the difference between conditions (proposal abstract and Section 4; D16).

The project's claim is a difference between conditions (RAG against no-retrieval), so the quantity to report is
the difference with its own interval. Both conditions answer the same queries on the
same captures, so the comparison is paired by capture (D3): for each capture, the mean score of run A
minus the mean score of the baseline run, then the mean of those differences over captures, with a
percentile bootstrap over captures (same settings as eval/score.py). An interval that excludes zero is
the evidence for a difference; overlap of the two runs' own intervals is not the test.

Inputs are the scored rows written by scripts/score_run.py (scored_rows.jsonl). Standard library only.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, Mapping, Sequence

from .metrics import bootstrap_ci
from .score import ALPHA, BOOTSTRAP_SEED, COLUMNS, RESAMPLES, key_of

# The score views that are compared: (title, score kept per query, 2 = F1).
COMPARED = (("F1 sub-technique (headline)", "sub", 2), ("F1 technique level (D2)", "tech", 2),
            ("F1 expanded key (D24)", "sub_expanded", 2), ("F1 IDs only (D8)", "sub_ids_only", 2))


def check_same_questions(rows_a: Sequence[Mapping], rows_b: Sequence[Mapping]) -> None:
    """A paired comparison needs the same scored questions in both runs."""
    # Both runs must hold exactly the same queries, on the same captures.
    a, b = {key_of(r) for r in rows_a}, {key_of(r) for r in rows_b}
    if a != b:
        raise ValueError(f"the runs do not cover the same questions: {len(a - b)} only in the first, "
                         f"{len(b - a)} only in the second")
    cap_a = {key_of(r): r["capture_id"] for r in rows_a}
    if any(cap_a[key_of(r)] != r["capture_id"] for r in rows_b):
        raise ValueError("the runs disagree on the capture of a question")


def _capture_means(rows, metric, idx, keep) -> dict[str, float]:
    """The mean score of each capture, over its queries that pass the filter."""
    by_cap: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        if keep(r):
            by_cap[r["capture_id"]].append(r[metric][idx])
    return {c: sum(v) / len(v) for c, v in by_cap.items()}


def paired_difference(rows: Sequence[Mapping], baseline_rows: Sequence[Mapping], metric: str = "sub", idx: int = 2,
                      keep: Callable[[Mapping], bool] = lambda r: True) -> dict:
    """Mean over captures of (run minus baseline), with a bootstrap interval over captures.

    Also returns each run's own mean and the number of captures where the run is higher, equal or lower.
    """
    a, b = _capture_means(rows, metric, idx, keep), _capture_means(baseline_rows, metric, idx, keep)
    if set(a) != set(b):
        raise ValueError("the runs do not cover the same captures")
    caps = sorted(a)
    if not caps:
        return {"captures": 0}
    # One difference per capture, then the mean difference and its bootstrap interval over captures.
    diffs = [a[c] - b[c] for c in caps]
    lo, hi = bootstrap_ci(diffs, resamples=RESAMPLES, seed=BOOTSTRAP_SEED, alpha=ALPHA)
    n = len(caps)
    return {"captures": n, "run": sum(a.values()) / n, "baseline": sum(b.values()) / n,
            "difference": sum(diffs) / n, "lo": lo, "hi": hi,
            "higher": sum(d > 1e-12 for d in diffs), "equal": sum(abs(d) <= 1e-12 for d in diffs),
            "lower": sum(d < -1e-12 for d in diffs)}


def compare(rows: Sequence[Mapping], baseline_rows: Sequence[Mapping]) -> dict:
    """Paired differences for every compared view and reporting column. No capture IDs in the output."""
    check_same_questions(rows, baseline_rows)
    out = {}
    for name, metric, idx in COMPARED:
        out[name] = {f"{g} {u}": paired_difference(
            rows, baseline_rows, metric, idx, lambda r, g=g, u=u: r["group"] == g and r["use"] == u)
            for g, u in COLUMNS}
    return out


def fmt_diff(cell: Mapping) -> str:
    """One table cell as text: difference [interval] c=captures, then captures where the run is higher / equal
    / lower.
    """
    if not cell["captures"]:
        return "-"
    return (f"{cell['difference']:+.2f} [{cell['lo']:+.2f}, {cell['hi']:+.2f}] "
            f"c={cell['captures']} +{cell['higher']}/={cell['equal']}/-{cell['lower']}")


def render_comparison(comparison: Mapping, title: str) -> str:
    cols = [f"{g} {u}" for g, u in COLUMNS]
    lines = [title, f"{'view':<30}" + "".join(f"| {c:<38}" for c in cols)]
    for name, cells in comparison.items():
        lines.append(f"{name:<30}" + "".join(f"| {fmt_diff(cells[c]):<38}" for c in cols))
    return "\n".join(lines)
