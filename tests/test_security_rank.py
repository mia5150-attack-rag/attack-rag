from attack_rag.retrieval.security_rank import evidence_features, security_rerank
from attack_rag.schemas import LogChunk, RetrievedChunk


def hit(i, text):
    return RetrievedChunk(LogChunk(f'event:{i}', 'dev', text), 1-i/100)


def test_payload_promoted_without_losing_hits_or_mutating_scores():
    hits = [hit(i, 'EventID: 10\nImage: lsass.exe') for i in range(5)]
    hits.append(hit(5, 'CommandLine: example.exe --operation argument'))
    result = security_rerank(hits)
    assert result[0] is hits[5]
    assert {id(x) for x in result} == {id(x) for x in hits}
    assert len(result) == len(hits)


def test_names_ids_and_headers_are_not_security_strength():
    text = 'EventID: 10\nImage: lsass.exe\nTechnique: T1003.001\nHostname: victim'
    assert not any(evidence_features(text).values())


def test_actor_target_needs_operation_detail():
    text = 'SourceImage: source.exe\nTargetImage: target.exe'
    assert not evidence_features(text)['process_access']
    assert evidence_features(text+'\nGrantedAccess: 0x1000')['process_access']


def test_stable_no_features_empty_and_missing_values():
    hits = [hit(i, 'CommandLine: -\nTargetFilename: null') for i in range(3)]
    assert security_rerank(hits) == hits
    assert security_rerank([]) == []


def test_credit_does_not_promote_a_far_tail_hit_to_front():
    hits = [hit(i, 'EventID: 1') for i in range(20)]
    hits[-1] = hit(19, 'CommandLine: example.exe --operation argument')
    result = security_rerank(hits)
    # Effective rank 13 ties original rank 13, whose dense-order tie wins.
    assert result.index(hits[-1]) == 14
