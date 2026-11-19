"""What these tests check: the structural profile of the development captures
(scripts/profile_dev_retrieval.py). They run without the project's capture data, a model or a GPU.
"""
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location("dev_profile",Path(__file__).parents[1]/"scripts/profile_dev_retrieval.py")
module=importlib.util.module_from_spec(spec)
# The CLI's sibling import is available in real script invocation.
import sys
sys.path.insert(0,str(Path(__file__).parents[1]/"scripts"))
try:
    spec.loader.exec_module(module)
finally:
    sys.path.pop(0)


def test_numeric_pid_normalization():
    assert module.pid_number("0x7c4")==module.pid_number("1988")==1988
    for value in (None,True,-1,"n/a","1.5","",{}):
        assert module.pid_number(value) is None


def test_only_incident_query_text_yields_anchors():
    qs=[{"query_id":"dev:i1","use":"incident","text":"Incident references process ID 1988 at 04:57:25 UTC for account demo.user; what happened?"},
        {"query_id":"dev:a1","use":"advisory","text":"process ID 123"}]
    anchors=module.query_anchors(qs)
    assert {(a['kind'],a['value']) for a in anchors}=={('pid','1988'),('clock','04:57:25'),('account','demo.user')}
    assert all(a['query_id']=='dev:i1' for a in anchors)
