import copy
import pytest
from scripts.rebuild_dev_search_graph import verify_copy, read_capture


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


@pytest.mark.parametrize('size', [0, 1, 4, 5])
def test_capture_reads_are_bounded_and_complete(size):
    class Store:
        calls = []
        def get(self, *, where, include, limit, offset):
            assert limit == 2 and where == {'capture_id':'dev'}
            self.calls.append(offset)
            ids = [str(i) for i in range(size)][offset:offset+limit]
            return {'ids':ids, 'embeddings':[[1.,0.] for _ in ids],
                    'metadatas':[{'capture_id':'dev'} for _ in ids]}
    store = Store()
    result = read_capture(store, 'dev', ['embeddings','metadatas'], page_size=2)
    assert result['ids'] == [str(i) for i in range(size)]
    assert len(result['embeddings']) == size


def test_paging_rejects_duplicate_ids_across_pages():
    class Store:
        def get(self, **kwargs):
            return {'ids':['same'], 'embeddings':[[1.,0.]]}
    with pytest.raises(AssertionError):
        read_capture(Store(), 'dev', ['embeddings'], page_size=1)
