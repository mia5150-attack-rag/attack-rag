"""What these tests check: answer resolution (eval/resolve.py, D8): valid IDs, revoked IDs, the exact-name
fallback, mismatches, repeats and the advisory candidate filter. They run without the project's capture
data, a model or a GPU.

Tests for eval/resolve.py (D8). The STIX bundle is synthetic, so no ATT&CK download is needed.
"""
import json

import pytest

from attack_rag.baseline.keyword import load_attack
from attack_rag.eval.resolve import (BY_ID, BY_ID_MAPPED, BY_NAME_BARE, BY_NAME_FULL, DROPPED, DROPPED_AMBIGUOUS,
                                     Catalogue, clean_id, load_catalogue, norm, related, resolve_answer)


def _ap(stix_id, tid, name, platforms=("Windows",), **extra):
    o = {"type": "attack-pattern", "id": stix_id, "name": name, "description": f"{name} description.",
         "external_references": [{"source_name": "mitre-attack", "external_id": tid}],
         "x_mitre_platforms": list(platforms)}
    o.update(extra)
    return o


BUNDLE = {"objects": [
    _ap("attack-pattern--1", "T1003", "OS Credential Dumping"),
    _ap("attack-pattern--2", "T1003.001", "LSASS Memory"),
    _ap("attack-pattern--3", "T1003.002", "Security Account Manager"),
    _ap("attack-pattern--4", "T1562.002", "Disable Windows Event Logging", revoked=True),
    _ap("attack-pattern--5", "T1685.001", "Disable Windows Event Logging"),
    _ap("attack-pattern--6", "T1078", "Valid Accounts"),
    _ap("attack-pattern--7", "T1078.003", "Local Accounts"),
    _ap("attack-pattern--8", "T1087", "Account Discovery"),
    _ap("attack-pattern--9", "T1087.001", "Local Accounts"),  # synthetic: a bare name shared by two techniques
    _ap("attack-pattern--10", "T1999", "Linux Only Technique", platforms=("Linux",)),
    _ap("attack-pattern--11", "T1998", "Deprecated Technique", x_mitre_deprecated=True),
    {"type": "relationship", "relationship_type": "revoked-by",
     "source_ref": "attack-pattern--4", "target_ref": "attack-pattern--5"},
]}


@pytest.fixture(scope="module")
def cat(tmp_path_factory):
    p = tmp_path_factory.mktemp("attack") / "bundle.json"
    p.write_text(json.dumps(BUNDLE), encoding="utf-8")
    return load_catalogue(p)


def test_loader_scope_and_names_match_the_baseline_loader(cat, tmp_path):
    p = tmp_path / "b.json"
    p.write_text(json.dumps(BUNDLE), encoding="utf-8")
    profiles, revoked = load_attack(p)
    assert set(cat.names) == set(profiles)
    assert dict(cat.revoked) == revoked == {"T1562.002": "T1685.001"}
    assert "T1999" not in cat.names and "T1998" not in cat.names
    assert cat.full_names["T1003.001"] == "OS Credential Dumping: LSASS Memory"
    assert cat.full_names["T1003"] == "OS Credential Dumping"


def test_norm_and_clean_id():
    assert norm("  `OS Credential Dumping:LSASS   Memory`. ") == "os credential dumping: lsass memory"
    assert clean_id(" t1003.001. ") == "T1003.001"
    assert clean_id("T1003.1") is None and clean_id("1003") is None and clean_id(None) is None


def test_related_is_parent_or_equal_only():
    assert related("T1003.001", "T1003") and related("T1003", "T1003.001") and related("T1003.001", "T1003.001")
    assert not related("T1003.001", "T1003.002")


def test_valid_id_is_kept(cat):
    r = resolve_answer([("T1003.001", "LSASS Memory")], cat)
    assert r.ids == ["T1003.001"] and r.kept_by_id == 1 and r.mismatched == 0
    assert r.items[0].path == BY_ID


def test_revoked_id_is_mapped_then_kept(cat):
    r = resolve_answer([("T1562.002", None)], cat)
    assert r.ids == ["T1685.001"] and r.kept_by_id == 1 and r.mapped_from_revoked == 1
    assert r.items[0].path == BY_ID_MAPPED


def test_invalid_id_recovered_by_full_name(cat):
    r = resolve_answer([("T9999", "OS Credential Dumping: LSASS Memory")], cat)
    assert r.ids == ["T1003.001"] and r.recovered_by_name == 1 and r.kept_by_id == 0
    assert r.items[0].path == BY_NAME_FULL


def test_missing_id_recovered_by_unique_bare_name_with_normalisation(cat):
    r = resolve_answer([(None, "lsass memory")], cat)
    assert r.ids == ["T1003.001"] and r.items[0].path == BY_NAME_BARE
    r = resolve_answer([("", "**Security Account Manager**")], cat)
    assert r.ids == ["T1003.002"]


def test_ambiguous_bare_name_is_dropped_and_counted(cat):
    r = resolve_answer([("T0000", "Local Accounts")], cat)
    assert r.ids == [] and r.dropped == 1 and r.dropped_ambiguous == 1
    assert r.items[0].path == DROPPED_AMBIGUOUS
    # The full form is not ambiguous.
    assert resolve_answer([(None, "Valid Accounts: Local Accounts")], cat).ids == ["T1078.003"]


def test_unknown_name_and_off_catalogue_techniques_are_dropped(cat):
    r = resolve_answer([("T1999", "Linux Only Technique"), (None, "Made Up Technique")], cat)
    assert r.ids == [] and r.dropped == 2 and r.items[0].path == DROPPED


def test_mismatch_keeps_the_id_and_counts_it(cat):
    r = resolve_answer([("T1003.001", "Security Account Manager")], cat)
    assert r.ids == ["T1003.001"] and r.mismatched == 1 and r.items[0].mismatch
    # A parent name for a sub-technique ID is consistent, not a mismatch.
    assert resolve_answer([("T1003.001", "OS Credential Dumping")], cat).mismatched == 0


def test_name_fallback_off_gives_the_ids_only_row(cat):
    items = [("T1003.001", None), ("T9999", "Security Account Manager"), (None, "LSASS Memory")]
    on = resolve_answer(items, cat, name_fallback=True)
    off = resolve_answer(items, cat, name_fallback=False)
    assert on.ids == ["T1003.001", "T1003.002"] and on.recovered_by_name == 2 and on.dropped == 0
    assert off.ids == ["T1003.001"] and off.recovered_by_name == 0 and off.dropped == 2


def test_duplicates_collapse_and_are_counted(cat):
    r = resolve_answer([("T1003.001", None), (None, "LSASS Memory"), ("t1003.001", "LSASS Memory")], cat)
    assert r.ids == ["T1003.001"] and r.duplicates == 2


def test_empty_or_unusable_answer_scores_as_empty_set(cat):
    assert resolve_answer([], cat).ids == []
    r = resolve_answer([("n/a", "no techniques found")], cat)
    assert r.ids == [] and r.dropped == 1


def test_advisory_candidates_filter_off_list_ids(cat):
    r = resolve_answer([("T1003.001", None), ("T1003.002", None), ("T1078.003", None)], cat,
                       candidates=["T1003", "T1087.001"])
    # A parent-only candidate covers its sub-techniques (D2). T1078.003 is not on the list.
    assert r.ids == ["T1003.001", "T1003.002"] and r.off_list == 1
    assert [i.off_list for i in r.items] == [False, False, True]
    assert resolve_answer([("T1078.003", None)], cat, candidates=None).ids == ["T1078.003"]


def test_counts_dict_has_the_reported_fields(cat):
    r = resolve_answer([("T1003.001", None)], cat)
    assert set(r.counts()) == {"kept_by_id", "mapped_from_revoked", "recovered_by_name", "dropped",
                               "dropped_ambiguous", "mismatched", "off_list", "duplicates"}


def test_catalogue_from_parts_without_a_bundle():
    c = Catalogue(names={"T1": "A"}, full_names={"T1": "A"}, revoked={"T0": "T1"})
    assert resolve_answer([("T0", None)], c).ids == []  # T0 is not of the T1234 form, so the ID path skips it
