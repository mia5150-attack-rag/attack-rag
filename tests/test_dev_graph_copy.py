import copy
import pytest
from scripts.rebuild_dev_search_graph import verify_copy


def sample():
    return {'ids':['a'], 'documents':['payload'], 'metadatas':[{'capture_id':'dev'}],
            'embeddings':[[1.,0.,0.]]}


def test_exact_copy():
    assert verify_copy(sample(), sample())['vectors_byte_equal']


def test_bounded_float_change():
    b=sample(); b['embeddings']=[[1.,1e-8,0.]]
    assert not verify_copy(sample(),b)['vectors_byte_equal']


@pytest.mark.parametrize('field,value', [('documents',['changed']),
    ('metadatas',[{'capture_id':'other'}]), ('ids',['other']),
    ('embeddings',[[1.,1e-4,0.]]), ('embeddings',[[float('nan'),0.,0.]])])
def test_reject_changed_content_or_vectors(field,value):
    b=copy.deepcopy(sample()); b[field]=value
    with pytest.raises(AssertionError): verify_copy(sample(),b)
