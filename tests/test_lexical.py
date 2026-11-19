"""What these tests check: the experimental keyword search over log chunks and the merging of ranked lists
(retrieval/lexical.py, experiment E4). They run without the project's capture data, a model or a GPU.
"""
import math
import pytest
from attack_rag.schemas import LogChunk
from attack_rag.retrieval.lexical import BM25Index,tokenize,reciprocal_rank_fusion


def chunk(key,text,capture='dev'):
    return LogChunk(key,capture,text,{'capture_id':capture})


def test_fixed_analyzer_preserves_identifier_terms():
    assert tokenize('Tool.EXE PID 1988 0x7C4')==['tool','exe','pid','1988','0x7c4']


def test_bm25_exact_terms_and_unknown_query():
    index=BM25Index([chunk('a','tool.exe command'),chunk('b','other command')])
    assert index.query('TOOL.exe')[0][0]=='a'
    assert index.query('missingword')==[]
    assert BM25Index([]).query('tool')==[]


def test_bm25_single_document_formula():
    score=BM25Index([chunk('a','word word')]).query('word')[0][1]
    assert score==pytest.approx(math.log(1+0.5/1.5)*2*2.2/(2+1.2))


def test_scope_duplicates_and_invalid_parameters():
    with pytest.raises(ValueError):BM25Index([chunk('a','x'),chunk('b','x','test')])
    with pytest.raises(ValueError):BM25Index([chunk('a','x'),chunk('a','y')])
    with pytest.raises(ValueError):BM25Index([],k1=-1)
    with pytest.raises(ValueError):BM25Index([]).query('x',0)


def test_fusion_two_lists_and_duplicate_protection():
    assert reciprocal_rank_fusion([['a','b'],['b','c']])[0]=='b'
    assert reciprocal_rank_fusion([['a','a','b'],['b']])==reciprocal_rank_fusion([['a','b'],['b']])


def test_fusion_ties_are_stable_and_limit_is_respected():
    assert reciprocal_rank_fusion([['z'],['a']],top_k=1)==['a']
    assert reciprocal_rank_fusion([[]])==[]
    with pytest.raises(ValueError):reciprocal_rank_fusion([],constant=0)
