"""Sanity controls on a scored run (proposal Section 4, Table 1 "Contamination"; D15).

A pipeline that looks too good is usually wrong (handbook, 'How projects fail'). The proposal commits to "a
label-shuffle control that should make scores collapse" and to reading outputs by hand.

Both controls work on a finished run's outputs.jsonl (eval/run.py), so they need no GPU and no new model
calls. Like eval/score.py, this module takes gold rows as dictionaries and reads no files.

Label-shuffle control. The same answers are rescored against answer keys moved between captures. If the
score does not fall, the evaluation is leaking or broken. Design:

- The unit moved is the capture (D3): every query of a capture receives the key of one other capture.
- Single-technique captures and LSASS campaigns are permuted separately, as they are reported (D3).
- Many permutations are drawn and the observed score is compared with their distribution. A single
  shuffle is noisy with few captures.
- The shuffled score is not expected to reach zero. Captures of one family often carry the same label,
  so a share of the moved keys equal the true ones. The LSASS campaigns have near-identical labels, so
  the control says little about them. With one capture in a group there is nothing to permute.
- Advisory: predictions are still restricted to the query's own candidate list (D23), while the key
  comes from another capture and may name techniques outside that list. Part of the advisory collapse
  therefore comes from the construction and not from the system.

Hand-review sample. A seeded sample of answers for reading by hand, with empty columns for the reviewer.
The sheet names captures and shows model output, so the query writer does not fill it in (D6).

Standard library only.
"""
from __future__ import annotations

import random
from collections import defaultdict
from typing import Iterable, Mapping, Sequence

from .metrics import prf_subtechnique
from .resolve import Catalogue, resolve_answer
from .score import COLUMNS, key_of

# The answer-key fields that the shuffle moves, and the columns of the hand-review sheet.
KEY_FIELDS = ("candidates_true", "labels", "labels_expanded")
REVIEW_COLUMNS = ("set", "query_id", "capture_id", "use", "question", "raw_model_output", "resolved_ids",
                  "evidence_chunk_ids", "reviewer", "date", "answer_supported_by_evidence", "notes")


def shuffle_gold(gold: Sequence[Mapping], seed: int) -> list[dict]:
    """Copies of the gold rows with the answer keys moved between captures (seeded).

    Captures are permuted within their group (single-technique, LSASS). A capture's n-th row of a use case
    takes the key fields of the donor capture's n-th row of that use case (candidates_true exists on
    advisory rows only). Every other field stays, so the
    rows still join to the same questions and outputs. A capture may draw itself.
    """
    # Group the answer-key rows by capture and use case. A capture is identified with its group (campaign or
    # not).
    rows_of: dict[tuple[bool, str], dict[str, list[Mapping]]] = defaultdict(lambda: defaultdict(list))
    for g in gold:
        rows_of[(bool(g["is_campaign"]), g["capture_id"])][g["use"]].append(g)
    rng = random.Random(seed)
    donor_of: dict[tuple[bool, str], tuple[bool, str]] = {}
    # Shuffle the captures of each group separately and pair each capture with a donor.
    for campaign in (False, True):
        caps = sorted(k for k in rows_of if k[0] == campaign)
        donors = list(caps)
        rng.shuffle(donors)
        donor_of.update(zip(caps, donors))
    # Give every row the key fields of the donor's row in the same position.
    out, position = [], defaultdict(int)
    for g in gold:
        cap = (bool(g["is_campaign"]), g["capture_id"])
        donor_rows = rows_of[donor_of[cap]][g["use"]]
        own_rows = rows_of[cap][g["use"]]
        if len(donor_rows) != len(own_rows):
            raise ValueError("captures in one group have different numbers of queries for a use case; "
                             "the keys cannot be moved row for row")
        i = position[(cap, g["use"])]
        position[(cap, g["use"])] += 1
        out.append({**g, **{f: donor_rows[i][f] for f in KEY_FIELDS if f in donor_rows[i]}})
    return out


def _resolved(outputs: Iterable[Mapping], questions: Iterable[Mapping], catalogue: Catalogue) -> dict:
    """(set, query_id) -> resolved ID list, as the headline scorer resolves it (name fallback, D23 filter)."""
    q_by = {key_of(q): q for q in questions}
    ids = {}
    for o in outputs:
        q = q_by[key_of(o)]
        candidates = q.get("candidates") if q.get("use") == "advisory" else None
        ids[key_of(o)] = resolve_answer([tuple(p) for p in o["answer_items"]], catalogue,
                                        candidates=candidates, name_fallback=True).ids
    return ids


def _column_means(resolved: Mapping, gold: Iterable[Mapping]) -> dict[tuple[str, str], tuple[float | None, int]]:
    """Headline F1 per reporting column: mean within capture, then across captures (D3). No bootstrap."""
    by_cap: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for g in gold:
        k = key_of(g)
        if k not in resolved:
            continue
        key = g["candidates_true"] if g["use"] == "advisory" else g["labels"]
        col = ("LSASS" if g["is_campaign"] else "single", g["use"])
        by_cap[col][g["capture_id"]].append(prf_subtechnique(resolved[k], key)[2])
    out = {}
    for col in COLUMNS:
        vals = [sum(v) / len(v) for v in by_cap[col].values()]
        out[col] = (sum(vals) / len(vals) if vals else None, len(vals))
    return out


def label_shuffle_control(outputs: Sequence[Mapping], gold: Sequence[Mapping], questions: Sequence[Mapping],
                          catalogue: Catalogue, n_shuffles: int = 200, seed: int = 5150) -> dict:
    """Rescore the same answers against n_shuffles capture-level label permutations.

    Per reporting column: observed F1 (sub-technique, published key, as the headline), the mean and the
    2.5 to 97.5 percentile range of the shuffled F1, and p, the share of shuffles scoring at least the
    observed value, computed as (count + 1) / (n_shuffles + 1). Columns with fewer than two captures are
    reported as not testable.
    """
    if n_shuffles < 1:
        raise ValueError("n_shuffles must be positive")
    # Resolve every answer once. Only the answer keys change between shuffles.
    resolved = _resolved(outputs, questions, catalogue)
    observed = _column_means(resolved, gold)
    draws: dict[tuple[str, str], list[float]] = defaultdict(list)
    rng = random.Random(seed)
    # Rescore against each shuffled key and collect the column means.
    for _ in range(n_shuffles):
        shuffled = _column_means(resolved, shuffle_gold(gold, rng.randrange(2**32)))
        for col, (mean, _n) in shuffled.items():
            if mean is not None:
                draws[col].append(mean)
    columns = {}
    for col in COLUMNS:
        obs, n_caps = observed[col]
        name = f"{col[0]} {col[1]}"
        if obs is None:
            columns[name] = {"captures": 0, "testable": False}
            continue
        # Summarise the shuffled scores for this column.
        vals = sorted(draws[col])
        cell = {"captures": n_caps, "testable": n_caps >= 2, "observed": obs}
        if n_caps >= 2:
            cell.update({"shuffled_mean": sum(vals) / len(vals),
                         "shuffled_lo": vals[int(0.025 * len(vals))],
                         "shuffled_hi": vals[min(len(vals) - 1, int(0.975 * len(vals)))],
                         "p": (sum(v >= obs - 1e-12 for v in vals) + 1) / (len(vals) + 1)})
        columns[name] = cell
    return {"n_shuffles": n_shuffles, "seed": seed, "columns": columns}


def render_shuffle(control: Mapping, title: str) -> str:
    lines = [title, f"{'column':<20}{'captures':>9}{'observed':>10}{'shuffled mean [2.5%, 97.5%]':>32}{'p':>8}"]
    for name, c in control["columns"].items():
        if not c["captures"]:
            continue
        if not c["testable"]:
            lines.append(f"{name:<20}{c['captures']:>9}{c['observed']:>10.2f}{'not testable (one capture)':>32}")
            continue
        rng = f"{c['shuffled_mean']:.2f} [{c['shuffled_lo']:.2f}, {c['shuffled_hi']:.2f}]"
        lines.append(f"{name:<20}{c['captures']:>9}{c['observed']:>10.2f}{rng:>32}{c['p']:>8.3f}")
    return "\n".join(lines)


def sample_for_review(outputs: Sequence[Mapping], n: int, seed: int) -> list[dict]:
    """Pick n outputs with a fixed seed for reading by hand (D15; config evaluation.hand_review_sample).

    The draw depends only on the set of (set, query_id) keys, n and the seed, not on the order of the
    file. Returns all outputs when there are n or fewer.
    """
    if n < 0:
        raise ValueError("n must not be negative")
    # Sort first, so the draw does not depend on the order of the answers file.
    ordered = sorted(outputs, key=key_of)
    if len(ordered) <= n:
        return [dict(o) for o in ordered]
    return [dict(o) for o in sorted(random.Random(seed).sample(ordered, n), key=key_of)]


def review_sheet(sample: Sequence[Mapping], questions: Iterable[Mapping], catalogue: Catalogue) -> list[dict]:
    """Rows for the hand-review sheet (REVIEW_COLUMNS). The last four columns are left empty for the reviewer."""
    q_by = {key_of(q): q for q in questions}
    resolved = _resolved(sample, q_by.values(), catalogue)
    rows = []
    for o in sample:
        q = q_by[key_of(o)]
        rows.append({"set": o.get("set", ""), "query_id": o["query_id"], "capture_id": o["capture_id"],
                     "use": q.get("use", ""), "question": q["text"], "raw_model_output": o["raw_model_output"],
                     "resolved_ids": " ".join(resolved[key_of(o)]),
                     "evidence_chunk_ids": " ".join(o.get("evidence_chunk_ids", [])),
                     "reviewer": "", "date": "", "answer_supported_by_evidence": "", "notes": ""})
    return rows
