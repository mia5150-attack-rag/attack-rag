"""What these tests check: the evaluation as a whole: saving answers and resuming, scoring with the study's
metric, the label-shuffle control, the hand-review sample and the comparison between conditions (D37, D15,
D16). They run without the project's capture data, a model or a GPU.

Tests for the two-stage evaluation runner: eval/run.py (generation) and eval/score.py (scoring).

Everything here is synthetic: invented captures, questions, gold rows and a small ATT&CK catalogue.
"""
import json

import pytest

from attack_rag.eval.resolve import Catalogue
from attack_rag.eval.run import (
    OUTPUTS,
    load_questions,
    read_outputs,
    run_generation,
    select_questions,
)
from attack_rag.eval.score import (
    aggregate,
    check_coverage,
    render,
    score_outputs,
    summarise,
)
from attack_rag.pipeline.attribute import parse_answer_items
from attack_rag.schemas import TriageResult

CAT = Catalogue(
    names={"T1003": "OS Credential Dumping", "T1003.001": "LSASS Memory", "T1047": "Windows Management Instrumentation",
           "T1055": "Process Injection", "T1218": "System Binary Proxy Execution"},
    full_names={"T1003": "OS Credential Dumping", "T1003.001": "OS Credential Dumping: LSASS Memory",
                "T1047": "Windows Management Instrumentation", "T1055": "Process Injection",
                "T1218": "System Binary Proxy Execution"},
    revoked={})
SPLIT = {"cap-a": "dev", "cap-b": "dev", "cap-l": "dev", "cap-t": "test"}


def q(qid, cap, use, candidates=None, anchor=""):
    row = {"query_id": qid, "capture_id": cap, "use": use, "anchor_type": anchor, "text": f"question {qid}",
           "set": "v0002"}
    if candidates:
        row["candidates"] = candidates
    return row


QUESTIONS = [
    q("a1", "cap-a", "advisory", ["T1003.001", "T1047", "T1055"]),
    q("a2", "cap-a", "proactive"),
    q("b1", "cap-b", "proactive"),
    q("l1", "cap-l", "incident", anchor="user"),
    q("l2", "cap-l", "incident", anchor="time"),
    q("t1", "cap-t", "proactive"),
]


def g(qid, cap, use, labels, campaign=False, candidates_true=None, expanded=None):
    return {"set": "v0002", "query_id": qid, "capture_id": cap, "use": use, "is_campaign": campaign,
            "candidates_true": candidates_true or [], "labels": labels, "labels_expanded": expanded or labels}


GOLD = [
    g("a1", "cap-a", "advisory", ["T1003.001"], candidates_true=["T1003.001"]),
    g("a2", "cap-a", "proactive", ["T1003.001"], expanded=["T1003.001", "T1047"]),
    g("b1", "cap-b", "proactive", ["T1047"]),
    g("l1", "cap-l", "incident", ["T1003.001", "T1055"], campaign=True),
    g("l2", "cap-l", "incident", ["T1003.001", "T1055"], campaign=True),
]
ANSWERS = {
    "question a1": "Techniques:\nT1003.001 | OS Credential Dumping: LSASS Memory\nT1218 | System Binary Proxy Execution",
    "question a2": "Techniques:\nT1003.001 | OS Credential Dumping: LSASS Memory\nT1047 | Windows Management Instrumentation",
    "question b1": "Techniques:\nT9999 | Windows Management Instrumentation",
    "question l1": "Techniques:\nT1003.001 | OS Credential Dumping: LSASS Memory",
    "question l2": "Techniques:\nNONE",
}


class FakeSystem:
    def __init__(self, fail_on=None):
        self.calls, self.fail_on = [], fail_on

    def answer(self, query, capture_ids=None):
        if query == self.fail_on:
            raise RuntimeError("session lost")
        self.calls.append((query, capture_ids))
        text = ANSWERS[query]
        return TriageResult(query=query, summary="", predicted_techniques=(), evidence_chunk_ids=("event:x",),
                            raw_model_output=text, system="fake", answer_items=parse_answer_items(text))


def dev_questions():
    return select_questions(QUESTIONS, SPLIT, "dev")


# --- generation -------------------------------------------------------------

def test_select_questions_filters_by_split_and_guards_test():
    assert [x["query_id"] for x in dev_questions()] == ["a1", "a2", "b1", "l1", "l2"]
    with pytest.raises(PermissionError):
        select_questions(QUESTIONS, SPLIT, "test")
    assert [x["query_id"] for x in select_questions(QUESTIONS, SPLIT, "test", allow_test=True)] == ["t1"]
    with pytest.raises(ValueError):
        select_questions(QUESTIONS, SPLIT, "train", allow_test=True)
    with pytest.raises(KeyError):
        select_questions([q("z", "cap-unknown", "proactive")], SPLIT, "dev")


def test_load_questions_tags_the_set(tmp_path):
    p = tmp_path / "x_queries.jsonl"
    p.write_text(json.dumps({"query_id": "a", "capture_id": "c", "text": "t"}) + "\n", encoding="utf-8")
    assert load_questions(p, "x")[0]["set"] == "x"
    p.write_text(json.dumps({"query_id": "a", "capture_id": "c"}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_questions(p, "x")


def test_run_writes_one_line_per_question_and_passes_only_text_and_scope(tmp_path):
    system = FakeSystem()
    counts = run_generation(system, dev_questions(), tmp_path, system_name="fake")
    assert counts == {"total": 5, "already_done": 0, "answered": 5, "remaining": 0}
    assert system.calls[0] == ("question a1", ("cap-a",))
    rows = read_outputs(tmp_path / OUTPUTS)
    assert [r["query_id"] for r in rows] == ["a1", "a2", "b1", "l1", "l2"]
    assert rows[0]["answer_items"][1] == ["T1218", "System Binary Proxy Execution"]
    assert set(rows[0]) == {"set", "query_id", "capture_id", "system", "answer_items", "summary",
                            "raw_model_output", "evidence_chunk_ids", "seconds", "usage"}


def test_run_resumes_after_a_failure_and_skips_finished_questions(tmp_path):
    with pytest.raises(RuntimeError):
        run_generation(FakeSystem(fail_on="question b1"), dev_questions(), tmp_path, system_name="fake")
    assert len(read_outputs(tmp_path / OUTPUTS)) == 2
    system = FakeSystem()
    counts = run_generation(system, dev_questions(), tmp_path, system_name="fake")
    assert counts == {"total": 5, "already_done": 2, "answered": 3, "remaining": 0}
    assert [c[0] for c in system.calls] == ["question b1", "question l1", "question l2"]
    assert len(read_outputs(tmp_path / OUTPUTS)) == 5


def test_run_repairs_a_partial_last_line(tmp_path):
    run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake", limit=2)
    path = tmp_path / OUTPUTS
    with open(path, "ab") as f:
        f.write(b'{"set": "v0002", "query_id": "b1", "capt')
    counts = run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake")
    assert counts["already_done"] == 2 and counts["answered"] == 3
    assert [r["query_id"] for r in read_outputs(path)] == ["a1", "a2", "b1", "l1", "l2"]


def test_run_refuses_a_bad_middle_line_a_foreign_directory_and_no_resume(tmp_path):
    run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake", limit=2)
    with pytest.raises(FileExistsError):
        run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake", resume=False)
    with pytest.raises(ValueError):  # outputs from another question set
        run_generation(FakeSystem(), dev_questions()[2:], tmp_path, system_name="fake")
    path = tmp_path / OUTPUTS
    path.write_bytes(b"not json\n" + path.read_bytes())
    with pytest.raises(ValueError):
        run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake")


def test_limit_leaves_the_rest_for_the_next_session(tmp_path):
    counts = run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake", limit=1)
    assert counts == {"total": 5, "already_done": 0, "answered": 1, "remaining": 4}


# --- scoring ----------------------------------------------------------------

@pytest.fixture()
def rows(tmp_path):
    run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake")
    return score_outputs(read_outputs(tmp_path / OUTPUTS), GOLD, QUESTIONS, CAT)


def by_id(rows):
    return {r["query_id"]: r for r in rows}


def test_advisory_is_scored_on_the_candidate_list(rows):
    a1 = by_id(rows)["a1"]  # T1218 is off the candidate list: ignored and counted (D23)
    assert a1["sub"] == (1.0, 1.0, 1.0)
    assert a1["counts"]["off_list"] == 1 and a1["n_predicted"] == 1


def test_published_and_expanded_keys_differ(rows):
    a2 = by_id(rows)["a2"]  # one extra technique: wrong on the published key, right on the expanded key (D24)
    assert a2["sub"] == pytest.approx((0.5, 1.0, 2 / 3))
    assert a2["sub_expanded"] == (1.0, 1.0, 1.0)


def test_name_fallback_and_ids_only_row(rows):
    b1 = by_id(rows)["b1"]  # invalid ID, exact name: recovered in the headline, lost in the IDs-only row (D8)
    assert b1["sub"] == (1.0, 1.0, 1.0)
    assert b1["sub_ids_only"] == (0.0, 0.0, 0.0)
    assert b1["counts"]["recovered_by_name"] == 1


def test_empty_answer_scores_zero(rows):
    l2 = by_id(rows)["l2"]
    assert l2["sub"] == (0.0, 0.0, 0.0) and l2["n_predicted"] == 0


def test_aggregate_is_macro_by_capture(rows):
    # proactive, single: cap-a 2/3, cap-b 1.0 -> mean of the two captures
    cell = aggregate(rows, "sub", 2, lambda r: r["group"] == "single" and r["use"] == "proactive")
    assert cell["mean"] == pytest.approx((2 / 3 + 1.0) / 2)
    assert (cell["captures"], cell["queries"]) == (2, 2)
    # incident: one campaign with F1 2/3 and 0 -> its capture mean
    cell = aggregate(rows, "sub", 2, lambda r: r["use"] == "incident")
    assert cell["mean"] == pytest.approx(1 / 3) and cell["captures"] == 1
    assert aggregate(rows, keep=lambda r: False)["captures"] == 0


def test_summarise_has_no_capture_ids_and_splits_incident_by_anchor(rows):
    summary = summarise(rows, named={"cap-b"})
    text = json.dumps(summary) + render(summary, "title")
    assert "cap-" not in text
    assert set(summary["incident_by_anchor_type"]) == {"time", "user"}
    assert summary["incident_by_anchor_type"]["user"]["mean"] == pytest.approx(2 / 3)
    no_named = summary["views"]["F1 without name-specific captures (D22)"]["single proactive"]
    assert no_named["captures"] == 1 and no_named["mean"] == pytest.approx(2 / 3)
    counts = summary["item_counts"]["LSASS incident"]
    assert counts["answers"] == 2 and counts["empty_answers"] == 1


def test_coverage_reports_missing_and_unexpected(tmp_path):
    run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake", limit=3)
    outs = read_outputs(tmp_path / OUTPUTS)
    assert check_coverage(outs, GOLD) == {"gold": 5, "answered": 3, "missing": 2, "unexpected": 0}
    assert check_coverage(outs, GOLD[:2])["unexpected"] == 1
    assert len(score_outputs(outs, GOLD, QUESTIONS, CAT)) == 3
    with pytest.raises(ValueError):
        check_coverage(outs + outs[:1], GOLD)


def test_scoring_rejects_a_capture_mismatch(tmp_path):
    run_generation(FakeSystem(), dev_questions(), tmp_path, system_name="fake", limit=1)
    outs = read_outputs(tmp_path / OUTPUTS)
    bad_gold = [dict(GOLD[0], capture_id="cap-b")]
    with pytest.raises(ValueError):
        score_outputs(outs, bad_gold, QUESTIONS, CAT)


# --- controls ---------------------------------------------------------------

from attack_rag.eval.controls import (  # noqa: E402
    KEY_FIELDS,
    label_shuffle_control,
    render_shuffle,
    review_sheet,
    sample_for_review,
    shuffle_gold,
)

TECHS = ["T1003.001", "T1047", "T1055", "T1218", "T1003"]


def many(n_single=8, n_lsass=3, answer_right=True):
    """n single-technique captures with distinct-ish labels, each with one advisory and one proactive query."""
    questions, gold, outputs = [], [], []
    for i in range(n_single + n_lsass):
        campaign = i >= n_single
        cap, tech = f"cap-{i}", TECHS[i % len(TECHS)]
        uses = ["advisory", "proactive"] + (["incident"] if campaign else [])
        for use in uses:
            qid = f"{cap}:{use}"
            cand = TECHS if use == "advisory" else None
            questions.append(q(qid, cap, use, cand))
            gold.append(g(qid, cap, use, [tech], campaign=campaign, candidates_true=[tech] if cand else None))
            if use != "advisory":
                del gold[-1]["candidates_true"]  # as in the real gold files: advisory rows only
            said = tech if answer_right else TECHS[(i + 1) % len(TECHS)]
            outputs.append({"set": "v0002", "query_id": qid, "capture_id": cap, "answer_items": [[said, None]],
                            "raw_model_output": f"Techniques:\n{said}", "evidence_chunk_ids": ["event:x"]})
    return questions, gold, outputs


def test_shuffle_gold_moves_keys_between_captures_within_group_only():
    _, gold, _ = many()
    shuffled = shuffle_gold(gold, seed=1)
    assert shuffled == shuffle_gold(gold, seed=1) and shuffled != shuffle_gold(gold, seed=2)
    assert [(s["query_id"], s["capture_id"], s["use"], s["is_campaign"]) for s in shuffled] == \
           [(x["query_id"], x["capture_id"], x["use"], x["is_campaign"]) for x in gold]
    for group in (False, True):  # the multiset of keys in each group is unchanged
        for field in KEY_FIELDS:
            assert sorted(str(s.get(field)) for s in shuffled if s["is_campaign"] == group) == \
                   sorted(str(x.get(field)) for x in gold if x["is_campaign"] == group)
    assert any(s["labels"] != x["labels"] for s, x in zip(shuffled, gold))
    by_cap = {}
    for s in shuffled:  # one donor per capture: all its rows carry the same key here
        by_cap.setdefault(s["capture_id"], set()).add(tuple(s["labels"]))
    assert all(len(v) == 1 for v in by_cap.values())
    assert gold[0]["labels"] == ["T1003.001"]  # input not modified


def test_shuffle_gold_refuses_uneven_query_counts():
    _, gold, _ = many(n_single=3, n_lsass=0)
    with pytest.raises(ValueError):
        shuffle_gold(gold[:-1], seed=1)


def test_label_shuffle_collapses_a_correct_system():
    questions, gold, outputs = many()
    control = label_shuffle_control(outputs, gold, questions, CAT, n_shuffles=100, seed=7)
    cell = control["columns"]["single proactive"]
    assert cell["observed"] == 1.0 and cell["testable"]
    assert cell["shuffled_mean"] < 0.5 and cell["p"] < 0.05
    assert control == label_shuffle_control(outputs, gold, questions, CAT, n_shuffles=100, seed=7)
    assert "single proactive" in render_shuffle(control, "t") and "cap-" not in json.dumps(control)


def test_label_shuffle_does_not_flag_a_system_at_chance():
    questions, gold, outputs = many(answer_right=False)
    cell = label_shuffle_control(outputs, gold, questions, CAT, n_shuffles=100, seed=7)["columns"]["single proactive"]
    # one capture has a parent-only label (T1003) that the wrong answer T1003.001 matches under D2
    assert cell["observed"] == pytest.approx(1 / 8) and cell["p"] > 0.05


def test_label_shuffle_marks_single_capture_groups_not_testable():
    questions, gold, outputs = many(n_single=4, n_lsass=1)
    cols = label_shuffle_control(outputs, gold, questions, CAT, n_shuffles=10)["columns"]
    assert cols["LSASS incident"]["testable"] is False and "p" not in cols["LSASS incident"]
    assert cols["single advisory"]["testable"] is True


def test_sample_for_review_is_seeded_and_order_independent():
    questions, _, outputs = many()
    sample = sample_for_review(outputs, 5, seed=3)
    assert len(sample) == 5 and sample == sample_for_review(list(reversed(outputs)), 5, seed=3)
    assert sample != sample_for_review(outputs, 5, seed=4)
    assert len(sample_for_review(outputs, 500, seed=3)) == len(outputs)
    sheet = review_sheet(sample, questions, CAT)
    assert sheet[0]["question"].startswith("question ") and sheet[0]["reviewer"] == ""
    assert sheet[0]["resolved_ids"] in TECHS


def test_keyword_predictions_convert_to_output_rows():
    from attack_rag.eval.run import outputs_from_keyword_predictions
    preds = [{"set": "v0002", "query_id": "a2", "capture_id": "cap-a", "variant": "whole capture", "k": 3,
              "predicted": ["T1003.001", "T1047", "T1218"]},
             {"set": "v0002", "query_id": "a2", "capture_id": "cap-a", "variant": "whole capture", "k": 1,
              "predicted": ["T1047"]}]
    rows = outputs_from_keyword_predictions(preds, "whole capture", 3)
    assert len(rows) == 1 and rows[0]["answer_items"] == [["T1003.001", None], ["T1047", None], ["T1218", None]]
    scored = score_outputs(rows, GOLD, QUESTIONS, CAT)
    assert scored[0]["sub"] == pytest.approx((1 / 3, 1.0, 0.5))
    with pytest.raises(ValueError):
        outputs_from_keyword_predictions(preds, "whole capture", 7)


# --- chance line, answer position, usage, paired comparison ----------------

def test_chance_line_and_answer_position(rows):
    a1 = by_id(rows)["a1"]  # 3 candidates, 1 true, 1 item kept: random F1 = 2 * (1/3) / 2
    assert a1["chance"][2] == pytest.approx(1 / 3)
    assert a1["first_is_true"] is True and a1["first_named"] is True
    assert by_id(rows)["l2"]["chance"][2] == 0.0 and by_id(rows)["a2"]["first_is_true"] is None
    position = summarise(rows)["advisory_answer_position"]["single"]
    assert position["true_listed_first"]["queries"] == 1 and position["decoy_first_queries"] == 0
    assert "Advisory answer position (D30)" in render(summarise(rows), "t")


def test_decoy_listed_first_and_named_is_counted():
    questions = [q("x1", "cap-a", "advisory", ["T1047", "T1003.001"])]
    gold = [g("x1", "cap-a", "advisory", ["T1003.001"], candidates_true=["T1003.001"])]
    outs = [{"set": "v0002", "query_id": "x1", "capture_id": "cap-a", "answer_items": [["T1047", None]]}]
    position = summarise(score_outputs(outs, gold, questions, CAT))["advisory_answer_position"]["single"]
    assert (position["decoy_first_queries"], position["decoy_first_and_named"]) == (1, 1)


def test_usage_is_recorded_and_totalled(tmp_path):
    from attack_rag.eval.run import usage_totals

    class WithUsage(FakeSystem):
        def answer(self, query, capture_ids=None):
            r = super().answer(query, capture_ids)
            return TriageResult(**{**r.__dict__, "usage": {"prompt_tokens": 100, "completion_tokens": 7}})

    run_generation(WithUsage(), dev_questions(), tmp_path, system_name="fake")
    totals = usage_totals(read_outputs(tmp_path / OUTPUTS))
    assert (totals["answers"], totals["tokens_in"], totals["tokens_out"]) == (5, 500, 35)
    assert usage_totals([{"seconds": 1.0}])["tokens_in"] is None
    assert "output_cap" not in totals


def test_answers_that_reach_the_answer_length_cap_are_counted():
    from attack_rag.eval.run import usage_totals
    rows = [{"usage": {"prompt_tokens": 10, "completion_tokens": n}} for n in (86, 512, 300, 512)]
    totals = usage_totals(rows, output_cap=512)
    assert (totals["output_cap"], totals["tokens_out_longest"], totals["answers_at_output_cap"]) == (512, 512, 2)
    assert usage_totals(rows, output_cap=1024)["answers_at_output_cap"] == 0
    dry = usage_totals([{"seconds": 1.0}], output_cap=512)  # a dry run reports no usage
    assert dry["tokens_out_longest"] is None and dry["answers_at_output_cap"] is None


def test_paired_difference_is_by_capture():
    from attack_rag.eval.compare import (
        check_same_questions,
        compare,
        paired_difference,
        render_comparison,
    )
    questions, gold, right = many(n_single=6, n_lsass=2)
    _, _, wrong = many(n_single=6, n_lsass=2, answer_right=False)
    mixed = right[:6] + wrong[6:]  # right on the first three single captures, wrong elsewhere
    rows_right = score_outputs(right, gold, questions, CAT)
    rows_mixed = score_outputs(mixed, gold, questions, CAT)
    keep = lambda r: r["group"] == "single" and r["use"] == "proactive"  # noqa: E731
    d = paired_difference(rows_right, rows_mixed, keep=keep)
    assert d["captures"] == 6 and d["run"] == 1.0
    assert d["difference"] == pytest.approx(d["run"] - d["baseline"]) and d["lo"] <= d["difference"] <= d["hi"]
    # captures 3 to 5 get the wrong answer; on capture 4 it still matches the parent-only label (D2)
    assert (d["higher"], d["equal"], d["lower"]) == (2, 4, 0) and d["lo"] >= 0
    same = paired_difference(rows_right, rows_right, keep=keep)
    assert (same["difference"], same["lo"], same["hi"], same["equal"]) == (0.0, 0.0, 0.0, 6)
    text = render_comparison(compare(rows_right, rows_mixed), "t")
    assert "cap-" not in text and "+2/=4/-0" in text
    with pytest.raises(ValueError):
        check_same_questions(rows_right, rows_mixed[1:])
