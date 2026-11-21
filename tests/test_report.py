"""What these tests check: the report tables and the main figure are built from pooled scores only, show the
numbers of scores.json unchanged, and refuse runs that cannot share a table (report Section 4; D16, D15).

The scores are made up. No run, label or capture is read.
"""
import pytest

from attack_rag.eval.report import (
    CHANCE,
    COLUMN_KEYS,
    HEADLINE,
    controls_table,
    items_table,
    main_table,
    secondary_table,
    splits_table,
    to_latex,
    to_text,
)

COUNTS = ("kept_by_id", "mapped_from_revoked", "recovered_by_name", "dropped", "dropped_ambiguous", "mismatched",
          "off_list", "duplicates")


def cell(mean, captures=5):
    if not captures:
        return {"mean": None, "lo": None, "hi": None, "captures": 0, "queries": 0}
    return {"mean": mean, "lo": mean - 0.05, "hi": mean + 0.05, "captures": captures, "queries": captures * 3}


def scores(system, run_id, level, split="dev", shuffle=True, dry_run=False):
    """A scores.json content as scripts/score_run.py writes it, with one score level for every column."""
    views = {name: {c: cell(level + i * 0.01) for i, c in enumerate(COLUMN_KEYS)}
             for name in (HEADLINE, "precision", "recall", "F1 technique level (D2)", "F1 expanded key (D24)",
                          "F1 IDs only (D8)", "F1 without name-specific captures (D22)")}
    views[CHANCE] = {c: cell(0.2) for c in COLUMN_KEYS}
    result = {"coverage": {"gold": 48, "answered": 48, "missing": 0, "unexpected": 0}, "views": views,
              "incident_by_anchor_type": {"time": cell(level), "user": cell(level)},
              "item_counts": {c: {"answers": 9, "empty_answers": 1, **{k: 2 for k in COUNTS}} for c in COLUMN_KEYS},
              "advisory_answer_position": {"single": {"true_listed_first": cell(level), "true_listed_later": cell(level),
                                                      "decoy_first_queries": 4, "decoy_first_and_named": 1}}}
    if shuffle:
        result["label_shuffle"] = {"n_shuffles": 200, "seed": 5150, "columns": {
            c: {"captures": 5, "testable": True, "observed": level, "shuffled_mean": 0.1, "shuffled_lo": 0.05,
                "shuffled_hi": 0.15, "p": 0.005} for c in COLUMN_KEYS}}
        result["label_shuffle"]["columns"]["LSASS incident"] = {"captures": 1, "testable": False, "observed": level}
    return {"run_id": run_id, "system": system, "split": split, "dry_run": dry_run, "sets": {"v0002": result}}


def three_runs():
    return [scores("rag", "r", 0.6), scores("keyword", "k", 0.4), scores("unguided", "u", 0.5)]


def test_main_table_orders_conditions_and_copies_the_scores():
    table = main_table(three_runs(), "v0002")
    assert [r[0] for r in table["rows"]] == ["Keyword baseline", "No-retrieval", "RAG", "Captures"]
    assert table["rows"][0][1] == "0.40 [0.35, 0.45]"
    assert table["rows"][2][5] == "0.64 [0.59, 0.69]"
    assert table["rows"][-1][1:] == ["5"] * 5
    assert len(table["columns"]) == 6


def test_main_table_adds_a_signed_difference_row_from_the_comparison_file():
    diff = {"captures": 5, "difference": 0.1, "lo": -0.02, "hi": 0.2}
    comparison = {"split": "dev", "baseline": "u", "sets": {"v0002": {"r": {HEADLINE: {c: diff for c in COLUMN_KEYS}}}}}
    table = main_table(three_runs(), "v0002", comparison)
    assert table["rows"][3] == ["RAG minus No-retrieval"] + ["+0.10 [-0.02, +0.20]"] * 5


def test_comparison_must_refer_to_the_runs_given():
    comparison = {"split": "dev", "baseline": "other", "sets": {"v0002": {}}}
    with pytest.raises(ValueError, match="baseline"):
        main_table(three_runs(), "v0002", comparison)


def test_runs_on_different_splits_or_of_one_system_are_refused():
    with pytest.raises(ValueError, match="different splits"):
        main_table([scores("rag", "r", 0.6), scores("keyword", "k", 0.4, split="test")], "v0002")
    with pytest.raises(ValueError, match="same system"):
        main_table([scores("rag", "r", 0.6), scores("rag", "r2", 0.4)], "v0002")
    with pytest.raises(ValueError, match="not in"):
        main_table(three_runs(), "check_v1")


def test_empty_cell_is_a_dash_and_a_dry_run_is_named():
    run = scores("unguided", "u", 0.5, dry_run=True)
    run["sets"]["v0002"]["views"][HEADLINE]["LSASS incident"] = cell(0, captures=0)
    table = main_table([run], "v0002")
    assert table["rows"][0][0] == "No-retrieval (dry run)"
    assert table["rows"][0][5] == "--" and table["rows"][-1][5] == "--"


def test_controls_table_shows_chance_shuffle_and_untestable_columns():
    table = controls_table([scores("keyword", "k", 0.4), scores("rag", "r", 0.6, shuffle=False)], "v0002")
    rows = {(r[0], r[1]): r[2:] for r in table["rows"]}
    assert rows[("Keyword baseline", "Random answer, same size")] == ["0.20"] * 5
    assert rows[("Keyword baseline", "Shuffled labels")][0] == "0.10 [0.05, 0.15]"
    assert rows[("Keyword baseline", "Shuffled labels")][4] == "--"
    assert rows[("Keyword baseline", "p")][:2] == ["0.005", "0.005"]
    assert ("RAG", "Shuffled labels") not in rows and ("RAG", "Observed") in rows


def test_other_tables_have_one_cell_per_column():
    runs = three_runs()
    for table in (secondary_table(runs, "v0002"), items_table(runs, "v0002"), splits_table(runs, "v0002")):
        assert table["rows"] and all(len(r) == len(table["columns"]) for r in table["rows"])
    assert len(secondary_table(runs, "v0002")["rows"]) == 12
    assert splits_table(runs, "v0002")["columns"] == ["Queries", "Keyword baseline", "No-retrieval", "RAG"]


def test_latex_is_well_formed_and_escapes_special_characters():
    table = secondary_table(three_runs(), "v0002")
    tex = to_latex(table, "tab:secondary-v0002")
    body = [line for line in tex.splitlines() if line.strip().endswith(r"\\")]
    assert len(body) == len(table["rows"]) + 1
    assert all(line.count("&") == len(table["columns"]) - 1 for line in body)
    assert r"95\%" in to_latex(main_table(three_runs(), "v0002"), "tab:main")
    assert tex.count("Technique level") == 1  # a repeated first cell is left empty
    assert r"\toprule" in tex and r"\bottomrule" in tex and r"\label{tab:secondary-v0002}" in tex
    assert to_text(table).splitlines()[0] == table["title"]


def test_main_figure_is_written(tmp_path):
    pytest.importorskip("matplotlib")
    from attack_rag.eval.figure import main_figure
    files = main_figure(three_runs(), "v0002", tmp_path / "fig_main_v0002")
    assert [f.suffix for f in files] == [".pdf", ".png"] and all(f.stat().st_size > 1000 for f in files)
