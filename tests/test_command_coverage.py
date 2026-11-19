"""What these tests check: the command-coverage diagnostic of the retrieval experiments
(scripts/audit_command_coverage.py). They run without the project's capture data, a model or a GPU.
"""
import importlib.util
from pathlib import Path
import sys

spec=importlib.util.spec_from_file_location('command_audit',Path(__file__).parents[1]/'scripts/audit_command_coverage.py')
module=importlib.util.module_from_spec(spec)
sys.path.insert(0,str(Path(__file__).parents[1]/'scripts'))
try:
    spec.loader.exec_module(module)
finally:
    sys.path.pop(0)


def test_span_coverage_merges_overlapping_and_adjacent_parts():
    assert module.covered_characters([(0,10),(8,15),(15,30)],5,25)==20


def test_span_coverage_reports_partial_and_empty():
    assert module.covered_characters([(0,4),(10,12)],2,14)==4
    assert module.covered_characters([],2,14)==0
    assert module.covered_characters([(20,30)],2,14)==0


def test_missing_reference_lookup_does_not_add_false_event_hits():
    from collections import defaultdict
    selected=defaultdict(list,{'retrieved':[(0,10)]})
    refs={'retrieved':{'start':0,'end':10},'missing':{'start':0,'end':10}}
    result=module.command_coverage(selected,refs)
    assert result['reference_events_hit']==1
    assert result['complete_command_fields']==1
    assert result['complete_reference_keys']==['retrieved']
    assert set(selected)=={'retrieved'}
