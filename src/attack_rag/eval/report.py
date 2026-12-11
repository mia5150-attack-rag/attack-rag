"""Tables of the final report, built from scored runs (report Section 4.2, Table 1; Appendix G.1, Table G1;
Appendix E.3 for the controls; D16, D15).

Every number in the report's tables is taken from a file that a script wrote, so that no number is typed by hand
(README, "The numbers in the report must match the manifests"). This module turns the pooled scores of the conditions
(keyword baseline, no-retrieval, and one retrieval condition, system `rag`) into tables and writes them as LaTeX for
the NeurIPS template.

Inputs are pooled files only: the scores.json that scripts/score_run.py writes for each run, and the comparison
file that scripts/compare_runs.py writes with --out. Neither holds capture IDs or answers, so the query writer may
run this step (D6). The per-query file scored_rows.jsonl is never read here.

A table is a dictionary with a title, a list of column headings and a list of rows; every cell is text. The figure
of the main comparison is drawn in eval/figure.py from the same inputs.

Standard library only.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from .score import COLUMNS

# The names of the conditions in the report, keyed by the system name the code uses, in the order of the rows.
SYSTEM_NAMES = {"keyword": "Keyword baseline", "unguided": "No-retrieval", "rag": "RAG"}
SYSTEM_ORDER = ("keyword", "unguided", "rag")
# The five reporting columns (capture group and use case, D3) and their headings in the report.
COLUMN_KEYS = tuple(f"{g} {u}" for g, u in COLUMNS)
COLUMN_HEADS = {"single advisory": "Single, advisory", "single proactive": "Single, proactive",
                "LSASS advisory": "LSASS, advisory", "LSASS proactive": "LSASS, proactive",
                "LSASS incident": "LSASS, incident"}
# The score views of scores.json that the tables use, by the titles eval/score.py gives them.
HEADLINE = "F1 sub-technique (headline)"
CHANCE = "F1 random, same answer size"
SECONDARY_VIEWS = (("F1 technique level (D2)", "Technique level"), ("F1 expanded key (D24)", "Expanded answer key"),
                   ("F1 IDs only (D8)", "IDs only"),
                   ("F1 without name-specific captures (D22)", "Without name-specific captures"))
# The answer-item counts reported under D8, with their headings.
ITEM_COUNTS = (("answers", "Answers"), ("empty_answers", "Empty"), ("kept_by_id", "Kept by ID"),
               ("recovered_by_name", "By name"), ("dropped", "Dropped"), ("mismatched", "Mismatched"),
               ("off_list", "Off list"), ("duplicates", "Duplicates"))
EMPTY = "--"


def system_name(scores: Mapping) -> str:
    """The name of a run's condition as the report writes it. A dry run is marked, since it is not a result."""
    name = SYSTEM_NAMES.get(scores["system"], scores["system"])
    return f"{name} (dry run)" if scores.get("dry_run") else name


def order_runs(runs: Sequence[Mapping]) -> list[Mapping]:
    """The runs in the row order of the report: keyword baseline, no-retrieval, a retrieval condition (system
    `rag`), then any other system."""
    rank = {s: i for i, s in enumerate(SYSTEM_ORDER)}
    return sorted(runs, key=lambda s: (rank.get(s["system"], len(rank)), s["system"], s["run_id"]))


def check_runs(runs: Sequence[Mapping], set_name: str) -> None:
    """Runs can share a table only if they are on the same split, hold the query set, and are different conditions."""
    if not runs:
        raise ValueError("no runs given")
    if len({s["split"] for s in runs}) > 1:
        raise ValueError("the runs are on different splits: " + ", ".join(sorted({s["split"] for s in runs})))
    missing = [s["run_id"] for s in runs if set_name not in s["sets"]]
    if missing:
        raise ValueError(f"query set {set_name} is not in: " + ", ".join(missing))
    systems = [s["system"] for s in runs]
    if len(set(systems)) < len(systems):
        raise ValueError("two runs of the same system; give one run per condition")


def score_cell(cell: Mapping | None) -> str:
    """One score as text: mean [interval]. A dash when the cell has no captures."""
    if not cell or not cell.get("captures"):
        return EMPTY
    return f"{cell['mean']:.2f} [{cell['lo']:.2f}, {cell['hi']:.2f}]"


def difference_cell(cell: Mapping | None) -> str:
    """One paired difference as text: signed difference [interval] (eval/compare.py)."""
    if not cell or not cell.get("captures"):
        return EMPTY
    return f"{cell['difference']:+.2f} [{cell['lo']:+.2f}, {cell['hi']:+.2f}]"


def _heads() -> list[str]:
    return [COLUMN_HEADS[c] for c in COLUMN_KEYS]


def main_table(runs: Sequence[Mapping], set_name: str, comparison: Mapping | None = None) -> dict:
    """The main table of the report (Table 1, Section 4.2): the headline F1 of each condition per use case, and the
    difference between conditions.

    runs: the scores.json content of one run per condition. comparison: the content of the file written by
    scripts/compare_runs.py --out; each run it compares with its baseline run adds one difference row, paired by
    capture (D16). The last row gives the number of captures behind each column.
    """
    check_runs(runs, set_name)
    runs = order_runs(runs)
    rows = [[system_name(s)] + [score_cell(s["sets"][set_name]["views"][HEADLINE][c]) for c in COLUMN_KEYS]
            for s in runs]
    # Difference rows. The comparison file names runs by their run ID, so the condition names are looked up.
    if comparison:
        by_id = {s["run_id"]: s for s in runs}
        if comparison["split"] != runs[0]["split"]:
            raise ValueError("the comparison file is on another split than the runs")
        if comparison["baseline"] not in by_id:
            raise ValueError(f"the comparison's baseline run {comparison['baseline']} is not among the runs")
        base = system_name(by_id[comparison["baseline"]])
        for run_id, views in comparison["sets"].get(set_name, {}).items():
            if run_id not in by_id:
                raise ValueError(f"the comparison holds run {run_id}, which is not among the runs")
            rows.append([f"{system_name(by_id[run_id])} minus {base}"]
                        + [difference_cell(views[HEADLINE][c]) for c in COLUMN_KEYS])
    # Number of captures per column. Every condition answers the same queries, so the first run is read.
    first = runs[0]["sets"][set_name]["views"][HEADLINE]
    rows.append(["Captures"] + [str(first[c]["captures"]) if first[c]["captures"] else EMPTY for c in COLUMN_KEYS])
    return {"title": f"F1 at sub-technique level on the {runs[0]['split']} split, published labels ({set_name}). "
                     "Mean by capture with 95% bootstrap interval.",
            "columns": ["Condition"] + _heads(), "rows": rows}


def secondary_table(runs: Sequence[Mapping], set_name: str) -> dict:
    """The secondary results (report Section 4.3; Appendix G.1, Table G1): the same scores under the other match
    level, the expanded answer key, IDs only, and without the name-specific captures (D2, D24, D8, D22). One row per
    view and condition.
    """
    check_runs(runs, set_name)
    rows = []
    for view, label in SECONDARY_VIEWS:
        for s in order_runs(runs):
            cells = s["sets"][set_name]["views"].get(view)
            if cells is not None:
                rows.append([label, system_name(s)] + [score_cell(cells[c]) for c in COLUMN_KEYS])
    return {"title": f"Secondary views of F1 on the {runs[0]['split']} split ({set_name}).",
            "columns": ["View", "Condition"] + _heads(), "rows": rows}


def controls_table(runs: Sequence[Mapping], set_name: str) -> dict:
    """The controls on each condition (report Section 4.1 and Appendix E.3): the observed headline F1, the chance line
    and the label-shuffle control (D15).

    Per condition: the observed score, the expected score of a random answer of the same size, the mean and the
    2.5% to 97.5% range of the score under shuffled labels, and p, the share of shuffles at or above the observed
    score. A column with one capture cannot be shuffled and shows a dash.
    """
    check_runs(runs, set_name)
    rows = []
    for s in order_runs(runs):
        result = s["sets"][set_name]
        views, shuffle = result["views"], result.get("label_shuffle", {}).get("columns", {})
        name = system_name(s)
        rows.append([name, "Observed"] + [score_cell(views[HEADLINE][c]) for c in COLUMN_KEYS])
        rows.append([name, "Random answer, same size"]
                    + [f"{views[CHANCE][c]['mean']:.2f}" if views[CHANCE][c]["captures"] else EMPTY
                       for c in COLUMN_KEYS])
        if shuffle:
            tested = {c: shuffle.get(c, {}) for c in COLUMN_KEYS}
            rows.append([name, "Shuffled labels"]
                        + [f"{t['shuffled_mean']:.2f} [{t['shuffled_lo']:.2f}, {t['shuffled_hi']:.2f}]"
                           if t.get("testable") else EMPTY for t in tested.values()])
            rows.append([name, "p"] + [f"{t['p']:.3f}" if t.get("testable") else EMPTY for t in tested.values()])
    return {"title": f"Controls on the {runs[0]['split']} split ({set_name}): headline F1, chance line and "
                     "label-shuffle control.",
            "columns": ["Condition", "Row"] + _heads(), "rows": rows}


def items_table(runs: Sequence[Mapping], set_name: str) -> dict:
    """Answer-format statistics (report Appendix G.1, "Answer format"; D8): how the items of the answers were
    resolved, per condition and reporting column.
    """
    check_runs(runs, set_name)
    rows = []
    for s in order_runs(runs):
        counts = s["sets"][set_name]["item_counts"]
        for c in COLUMN_KEYS:
            if counts[c]["answers"]:
                rows.append([system_name(s), COLUMN_HEADS[c]] + [str(counts[c][k]) for k, _ in ITEM_COUNTS])
    return {"title": f"Answer items on the {runs[0]['split']} split ({set_name}), counts over all answers.",
            "columns": ["Condition", "Group and use case"] + [h for _, h in ITEM_COUNTS], "rows": rows}


def splits_table(runs: Sequence[Mapping], set_name: str) -> dict:
    """Two splits of the headline F1 (report Appendix G.1, "Incident anchors" and "Answer position"): incident queries
    by anchor type (D25), and advisory queries by whether the true technique is listed first among the candidates
    (D30).
    """
    check_runs(runs, set_name)
    runs = order_runs(runs)
    rows = []
    anchors = sorted({a for s in runs for a in s["sets"][set_name]["incident_by_anchor_type"]})
    for a in anchors:
        rows.append([f"LSASS incident, anchor: {a}"]
                    + [score_cell(s["sets"][set_name]["incident_by_anchor_type"].get(a)) for s in runs])
    for group, head in (("single", "Single advisory"), ("LSASS", "LSASS advisory")):
        for key, label in (("true_listed_first", "true technique listed first"),
                           ("true_listed_later", "true technique listed later")):
            cells = [s["sets"][set_name]["advisory_answer_position"].get(group, {}).get(key) for s in runs]
            if any(cells):
                rows.append([f"{head}, {label}"] + [score_cell(c) for c in cells])
    return {"title": f"Headline F1 by incident anchor type and by answer position on the {runs[0]['split']} split "
                     f"({set_name}).",
            "columns": ["Queries"] + [system_name(s) for s in runs], "rows": rows}


TABLES = (("main", main_table), ("secondary", secondary_table), ("controls", controls_table),
          ("items", items_table), ("splits", splits_table))


def to_text(table: Mapping) -> str:
    """The table as aligned plain text, for the console."""
    grid = [table["columns"]] + table["rows"]
    widths = [max(len(r[i]) for r in grid) for i in range(len(table["columns"]))]
    lines = [table["title"]] + ["  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in grid]
    return "\n".join(lines)


def _tex(text: str) -> str:
    """Escape the characters that LaTeX reads as commands."""
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#")):
        text = text.replace(a, b)
    return text


def to_latex(table: Mapping, label: str) -> str:
    """The table as a LaTeX table environment in the booktabs style the NeurIPS template uses.

    A row whose first cell repeats the row above it leaves that cell empty, so grouped rows read as a block.
    """
    n = len(table["columns"])
    lines = [r"\begin{table}[t]", r"  \caption{" + _tex(table["title"]) + "}", r"  \label{" + label + "}",
             r"  \centering", r"  \small", r"  \begin{tabular}{" + "l" * n + "}", r"    \toprule",
             "    " + " & ".join(_tex(c) for c in table["columns"]) + r" \\", r"    \midrule"]
    previous = None
    for row in table["rows"]:
        cells = list(row)
        if previous is not None and cells[0] == previous:
            cells[0] = ""
        previous = row[0]
        lines.append("    " + " & ".join(_tex(c) for c in cells) + r" \\")
    lines += [r"    \bottomrule", r"  \end{tabular}", r"\end{table}"]
    return "\n".join(lines) + "\n"
