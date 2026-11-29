import pytest

from scripts.audit_security_ranking import scoped_hits


def test_validator_row_has_no_top_level_capture_id():
    row = dict(query_id='q', k=50, hits=[dict(id='event:a', score=.9,
               text='EventID: 1', metadata={'capture_id':'dev'})])
    capture, hits = scoped_hits(row, {'q':'dev'})
    assert capture=='dev' and len(hits)==1
    assert hits[0].chunk.capture_id=='dev'


def test_saved_hit_scope_mismatch_is_rejected():
    row = dict(query_id='q', hits=[dict(id='event:a', score=.9,
               text='EventID: 1', metadata={'capture_id':'other'})])
    with pytest.raises(ValueError, match='outside'):
        scoped_hits(row, {'q':'dev'})
