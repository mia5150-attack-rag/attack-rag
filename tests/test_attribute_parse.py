"""What these tests check: reading a model's answer into (technique ID, technique name) items in the accepted
layouts (pipeline/attribute.py, D8). They run without the project's capture data, a model or a GPU.

Parser for D8 (pipeline/attribute.py). It extracts only; validation is tested in test_resolve.py.
"""
import pytest

from attack_rag.pipeline.attribute import parse_answer_items as parse
from attack_rag.schemas import AnswerItem as A


def test_pipe_lines():
    out = parse("T1003.001 | OS Credential Dumping: LSASS Memory\nT1059.001 | PowerShell")
    assert out == (A("T1003.001", "OS Credential Dumping: LSASS Memory"), A("T1059.001", "PowerShell"))


@pytest.mark.parametrize("line", [
    "- T1003.001: OS Credential Dumping: LSASS Memory",
    "1. **T1003.001** (OS Credential Dumping: LSASS Memory)",
    "* `T1003.001` - OS Credential Dumping: LSASS Memory.",
    "  t1003.001 — \"OS Credential Dumping: LSASS Memory\"",
])
def test_line_variants(line):
    (item,) = parse(line)
    assert item.technique_id.upper() == "T1003.001" and item.name == "OS Credential Dumping: LSASS Memory"


def test_id_only_and_hyphenated_name():
    assert parse("T1550.002") == (A("T1550.002", None),)
    assert parse("T1550.002 | Use Alternate Authentication Material: Pass the Hash") [0].name.endswith("Pass the Hash")
    assert parse("T1021.002 - SMB/Windows Admin Shares")[0].name == "SMB/Windows Admin Shares"


def test_ids_inside_sentences_and_nameless_lines_are_ignored():
    text = "The activity resembles T1059 usage.\n- OS Credential Dumping\nSummary: see T1003."
    assert parse(text) == ()


def test_malformed_id_is_kept_not_repaired():
    assert parse("T1003.1 | LSASS Memory") == (A("T1003.1", "LSASS Memory"),)


def test_duplicates_are_kept_for_the_scorer_to_count():
    assert len(parse("T1003.001 | LSASS Memory\nT1003.001 | LSASS Memory")) == 2


def test_json_list_and_fence_and_prose():
    text = 'Findings:\n```json\n[{"technique_id": "T1003.001", "technique_name": "OS Credential Dumping: LSASS Memory"},\n {"name": "Valid Accounts"}, {"id": "T1059"}]\n```\nDone.'
    assert parse(text) == (A("T1003.001", "OS Credential Dumping: LSASS Memory"), A(None, "Valid Accounts"), A("T1059", None))


def test_json_object_with_list_and_string_elements():
    assert parse('{"summary": "x", "techniques": ["T1003.001 | LSASS Memory", {"id": "T1078", "name": "Valid Accounts"}]}') \
        == (A("T1003.001", "LSASS Memory"), A("T1078", "Valid Accounts"))


def test_bracket_numbers_in_prose_do_not_break_json_search():
    assert parse('See [1] and [2].\n[{"id": "T1078"}]') == (A("T1078", None),)


def test_empty_and_garbage():
    assert parse("") == () and parse("No techniques found.") == () and parse('{"techniques": []}') == ()
    assert parse('{"techniques": [') == ()
    with pytest.raises(TypeError):
        parse(None)  # type: ignore[arg-type]


def test_layout_asked_for_in_the_proposed_prompt():
    """docs/PROMPT_PROPOSAL.md asks for this layout; the summary and header lines must not become items."""
    text = ("Summary: A process read memory of another process and a new service was installed.\n"
            "Techniques:\n"
            "T1003.001 | OS Credential Dumping: LSASS Memory\n"
            "T1543.003 | Create or Modify System Process: Windows Service\n")
    assert parse(text) == (A("T1003.001", "OS Credential Dumping: LSASS Memory"),
                           A("T1543.003", "Create or Modify System Process: Windows Service"))
    assert parse("Summary: Nothing suspicious.\nTechniques:\nNONE") == ()
    assert parse("Techniques:\nT#### | Technique Name") == ()
