"""What these tests check: the reference-field diagnostic of the retrieval experiments
(scripts/audit_reference_fields.py). They run without the project's capture data, a model or a GPU.
"""
import importlib.util
from pathlib import Path
import sys
import pytest

spec = importlib.util.spec_from_file_location('field_audit', Path(__file__).parents[1]/'scripts/audit_reference_fields.py')
module = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(Path(__file__).parents[1]/'scripts'))
try:
    spec.loader.exec_module(module)
finally:
    sys.path.pop(0)


def test_field_span_not_parent_substring():
    text = 'ParentCommandLine: x\nCommandLine: x'
    assert module.field_span(text, 'CommandLine', 'x') == (21, 35)


def test_missing_field_fails_closed():
    with pytest.raises(ValueError, match='missing'):
        module.field_span('Image: x', 'CommandLine', 'x')


def test_coverage_union_and_partial_ignore_unrelated_reads():
    refs = {'field':{'event_key':'a','start':10,'end':20}}
    selected = {'a':[(10,15),(12,20)],'other':[(0,100)]}
    assert module.field_coverage(selected, refs)['complete_field_ids'] == ['field']
    assert module.field_coverage({'a':[(10,15)]}, refs)['partial_field_ids'] == ['field']
    assert module.field_coverage({'other':[(0,100)]}, refs)['complete_field_ids'] == []


def test_formatting_omission_not_conflated_with_search_miss():
    refs, omitted = module.reference_field_spans('a', 'Kept: x', {'Kept':'x','Omitted':'y'}, ['Kept','Omitted'])
    assert set(refs) == {'a:Kept'}
    assert omitted == ['a:Omitted']
    with pytest.raises(KeyError):
        module.reference_field_spans('a', '', {}, ['NotInSource'])
