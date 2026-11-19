"""What these tests check: the retrieval experiments E7 and E8 (scripts/experimental_search_arms.py). They run
without the project's capture data, a model or a GPU.
"""
import copy
import importlib.util
from pathlib import Path
import sys
import pytest
from attack_rag.schemas import LogChunk
from attack_rag.ingest.chunk import read_cleaned_events,chunk_cleaned_event
from attack_rag.ingest.clean import compute_event_key

root = Path(__file__).parents[1]
sys.path.insert(0,str(root/'scripts'))
try:
    import experimental_search_arms as module
    import build_service_field_variant as variant
finally:
    sys.path.pop(0)


def chunk(key,cap='dev'):
    return LogChunk(key,cap,'evidence',{'capture_id':cap})


def test_round_robin_protect_dedup_and_limit():
    a,b,c,d = [chunk(k) for k in 'abcd']
    assert [x.chunk_id for x in module.round_robin([[a,c],[b,d]],3,[a])] == ['a','b','c']
    assert module.round_robin([],3,[],[a,b]) == [a,b]


def test_round_robin_rejects_cross_capture_and_invalid_metadata():
    with pytest.raises(ValueError,match='Cross-capture'):
        module.round_robin([[chunk('a'),chunk('b','other')]])
    with pytest.raises(ValueError,match='leakage'):
        module.round_robin([[LogChunk('a','dev','text',{'capture_id':'dev','technique':'no'})]])


def test_single_bucket_needs_no_search():
    class Collection:
        def query(self,**kwargs): raise AssertionError('No filtered search needed')
    assert module.diversified_groups(Collection(),[1.0],'dev',{'a':chunk('a')},'host') == []


def test_filter_contains_capture_and_bucket_and_rechecks_response():
    chunks = {key:LogChunk(key,'dev','text',{'capture_id':'dev','host':host}) for key,host in [('a','A'),('b','B')]}
    class Collection:
        def query(self,**kwargs):
            assert kwargs['where']['$and'][0] == {'capture_id':'dev'}
            host = kwargs['where']['$and'][1]['host']
            key = 'a' if host=='A' else 'b'
            return {'ids':[[key]],'documents':[['text']],'metadatas':[[dict(chunks[key].metadata)]]}
    assert len(module.diversified_groups(Collection(),[1.0],'dev',chunks,'host')) == 2
    class Bad(Collection):
        def query(self,**kwargs):
            result = super().query(**kwargs)
            result['metadatas'][0][0]['capture_id']='heldout'
            return result
    with pytest.raises(ValueError,match='scope'):
        module.diversified_groups(Bad(),[1.0],'dev',chunks,'host')


def test_variant_does_not_change_baseline_formatter_or_metadata():
    record = copy.deepcopy(next(read_cleaned_events(root/'tests/fixtures/cleaned_events_v1/cleaned_sample.jsonl')))
    record['event']['ServiceFileName']='example.exe --run'
    record['event']['ImagePath']='C:\\example.exe'
    baseline = chunk_cleaned_event(record)
    changed = variant.variant_chunk(record)
    assert 'ServiceFileName:' not in baseline.text and 'ImagePath:' not in baseline.text
    assert changed.text.startswith(baseline.text+'\n')
    assert 'ServiceFileName: example.exe --run' in changed.text
    assert changed.metadata == baseline.metadata
    assert chunk_cleaned_event(record) == baseline


def test_parent_search_excludes_repeated_prefix_terms():
    first = copy.deepcopy(next(read_cleaned_events(root/'tests/fixtures/cleaned_events_v1/cleaned_sample.jsonl')))
    first['event']={'CommandLine':'ordinary text'}
    second=copy.deepcopy(first)
    second['source']['line']+=1
    s=second['source']
    second['event_key']=compute_event_key(second['capture_id'],s['archive_sha256'],s['member_index'],s['line'])
    second['event']={'CommandLine':'uniqueforensicclue'}
    chunks, provenance={},{}
    for record in (first,second):
        original=chunk_cleaned_event(record)
        prefix='uniqueforensicclue '*20
        c=LogChunk(original.chunk_id,original.capture_id,prefix+original.text,original.metadata)
        chunks[c.chunk_id]=c
        provenance[c.chunk_id]={'prefix':prefix,'start':0,'end':len(original.text)}
    index=module.ParentLexical([first,second],chunks,provenance)
    assert [c.chunk_id for c in index.query('uniqueforensicclue')] == ['event:'+second['event_key']]
