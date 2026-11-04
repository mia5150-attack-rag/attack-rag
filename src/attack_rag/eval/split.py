"""Development/test split by capture (D5, option A).

One development capture per single-technique family and one LSASS campaign; everything else is test.
The trial capture is forced into development for its family, because the retrieval pilot already
iterated on it. Single-technique development captures are drawn from outside the hand-written
check-set sample, so the check set stays untouched by tuning; LSASS campaigns are all in that sample,
so the development campaign (and the trial capture, if sampled) is dropped from check-set scoring.
Uses capture metadata only.
"""
from __future__ import annotations

import random

LSASS = "LSASS-compound"


def draw_split(family_of: dict[str, str], check_sample: set[str], trial_capture: str,
               seed: int) -> dict[str, str]:
    """Return {capture_id: 'dev' | 'test'} with exactly one dev capture per family."""
    if trial_capture not in family_of:
        raise ValueError(f"trial capture {trial_capture} is not in the selection")
    by_family: dict[str, list[str]] = {}
    for cid, fam in family_of.items():
        by_family.setdefault(fam, []).append(cid)
    rng = random.Random(seed)
    dev = {trial_capture}
    for fam in sorted(by_family):
        if fam == family_of[trial_capture]:
            continue
        caps = sorted(by_family[fam])
        pool = caps if fam == LSASS else [c for c in caps if c not in check_sample]
        if not pool:
            raise ValueError(f"no eligible development capture in family {fam}")
        dev.add(rng.choice(pool))
    return {cid: ("dev" if cid in dev else "test") for cid in sorted(family_of)}
