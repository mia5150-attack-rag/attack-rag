"""What these tests check: the comparison of retrieval methods on the development captures, experiment E6
(scripts/compare_dev_retrieval.py). They run without the project's capture data, a model or a GPU.
"""
import importlib.util
import json
from pathlib import Path
import sys
import pytest

spec = importlib.util.spec_from_file_location('compare_dev', Path(__file__).parents[1]/'scripts/compare_dev_retrieval.py')
module = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(Path(__file__).parents[1]/'scripts'))
try:
    spec.loader.exec_module(module)
finally:
    sys.path.pop(0)


@pytest.mark.parametrize('ids', [['dev0'], ['dev0','dev1','dev2','dev3','dev4','dev5','heldout']])
def test_full_dev_scope_required_before_output_or_index_access(tmp_path, monkeypatch, ids):
    cases = tmp_path/'cases.json'
    cases.write_text(json.dumps([{'capture_id':capture} for capture in ids]))
    output = tmp_path/'output'
    monkeypatch.setattr(module, 'development_capture_ids', lambda _: [f'dev{i}' for i in range(7)])
    monkeypatch.setattr(sys, 'argv', ['compare', '--cases', str(cases), '--output-dir', str(output)])
    with pytest.raises(ValueError, match='Exactly all seven'):
        module.main()
    assert not output.exists()


def test_large_read_is_batched_after_scoping():
    class Collection:
        def count(self): return 3
        def get(self, **kwargs):
            if 'where' in kwargs:
                assert kwargs == {'where':{'capture_id':'dev'},'include':[]}
                return {'ids':['a','b','c']}
            ids = kwargs['ids']
            assert len(ids) <= 2
            return {'ids':ids,'documents':['text']*len(ids),'metadatas':[{'capture_id':'dev'}]*len(ids)}
    assert set(module.load_capture_chunks(Collection(),'dev',3,batch_size=2)) == {'a','b','c'}


def test_batched_read_rechecks_scope_before_exposing_chunks():
    class Collection:
        def count(self): return 1
        def get(self, **kwargs):
            if 'where' in kwargs: return {'ids':['a']}
            return {'ids':['a'],'documents':['text'],'metadatas':[{'capture_id':'heldout'}]}
    with pytest.raises(ValueError, match='scope'):
        module.load_capture_chunks(Collection(),'dev',1)
