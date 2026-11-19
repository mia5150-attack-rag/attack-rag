"""What these tests check: the check of development searches whose results changed after the time correction
(scripts/audit_timestamp_search_differences.py, D36). They run without the project's capture data, a model
or a GPU.
"""
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
try:
    spec = importlib.util.spec_from_file_location('timestamp_search_audit', ROOT / 'scripts/audit_timestamp_search_differences.py')
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
finally:
    sys.path.pop(0)


def row(key, score=0.5, text='evidence', vector='vector'):
    return {'id': key, 'score': score, 'text_sha256': text, 'vector_sha256': vector}


def test_rank_only_ties_are_not_membership_losses():
    result = audit.compare_hits([row('a'), row('b')], [row('b'), row('a')])
    assert not result['ranked_ids_equal'] and result['membership_equal']
    assert result['score_multiset_equal'] and result['text_multiset_equal']


def test_vector_tie_does_not_imply_identical_evidence():
    result = audit.compare_hits([row('a', text='first')], [row('b', text='different')])
    assert result['score_multiset_equal'] and result['vector_multiset_equal']
    assert not result['membership_equal'] and not result['text_multiset_equal']


def test_non_tie_distance_change_is_reported():
    result = audit.compare_hits([row('a', score=0.5)], [row('a', score=0.4)])
    assert result['ranked_ids_equal'] and not result['score_multiset_equal']


def test_equal_text_bag_is_not_equal_context_order():
    result = audit.compare_hits([row('a', text='one'), row('b', text='two')],
                                [row('b', text='two'), row('a', text='one')])
    assert result['text_multiset_equal'] and not result['ranked_text_equal']


def test_underfilled_results_are_not_reported_as_equal_payloads():
    result = audit.compare_hits([row('a'), row('b')], [row('a')])
    assert not result['membership_equal'] and not result['score_multiset_equal']
    assert not result['text_multiset_equal'] and not result['ranked_text_equal']
    assert result['retained_ids'] == 1
