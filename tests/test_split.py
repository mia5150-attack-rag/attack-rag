"""What these tests check: the split into development and test captures (eval/split.py, D5): one development
capture per family, drawn outside the check-set sample. They run without the project's capture data, a model
or a GPU.
"""
from attack_rag.eval.split import draw_split

FAMILIES = {
    **{f"A{i}": "T1003" for i in range(5)},
    **{f"B{i}": "T1021" for i in range(4)},
    **{f"L{i}": "LSASS-compound" for i in range(3)},
}
SAMPLE = {"A1", "B0", "B1", "L0", "L1", "L2"}


def test_one_dev_per_family_and_trial_forced():
    split = draw_split(FAMILIES, SAMPLE, "A1", seed=1)
    dev = {c for c, s in split.items() if s == "dev"}
    assert "A1" in dev
    assert len(dev) == 3
    assert {FAMILIES[c] for c in dev} == {"T1003", "T1021", "LSASS-compound"}


def test_single_technique_dev_outside_check_sample():
    for seed in range(20):
        split = draw_split(FAMILIES, SAMPLE, "A1", seed=seed)
        dev_b = [c for c, s in split.items() if s == "dev" and FAMILIES[c] == "T1021"]
        assert dev_b and dev_b[0] not in SAMPLE


def test_deterministic():
    assert draw_split(FAMILIES, SAMPLE, "A1", 7) == draw_split(FAMILIES, SAMPLE, "A1", 7)


def test_every_capture_assigned():
    assert set(draw_split(FAMILIES, SAMPLE, "A1", 3)) == set(FAMILIES)
