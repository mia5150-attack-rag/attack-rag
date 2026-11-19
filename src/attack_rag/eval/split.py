"""The split into development and test captures (D5, option A).

Rule: one development capture per single-technique family and one LSASS campaign. Every other capture is a
test capture. Retrieval and prompt work use the development captures only; the test captures are run once
per frozen configuration.

Two details:
- The trial capture is placed in development for its family, because the retrieval pilot had already been
adjusted on it.
- Single-technique development captures are drawn from outside the sample used by the hand-written check
set, so the check set is not touched by tuning. All LSASS campaigns are in that sample, so the development
campaign is left out of check-set scoring.

Uses capture metadata only, never events or labels beyond the family name. Run by scripts/draw_split.py with
seed 5150.
"""
from __future__ import annotations

import random

# The family name of the seven multi-step LSASS campaigns in the selection file.
LSASS = "LSASS-compound"


def draw_split(family_of: dict[str, str], check_sample: set[str], trial_capture: str,
               seed: int) -> dict[str, str]:
    """Assign every capture to 'dev' (development) or 'test'.

    family_of: capture ID -> family. check_sample: the captures used by the check set. Returns capture ID ->
    split, with exactly one development capture per family.
    """
    if trial_capture not in family_of:
        raise ValueError(f"trial capture {trial_capture} is not in the selection")
    # Group the captures by family.
    by_family: dict[str, list[str]] = {}
    for cid, fam in family_of.items():
        by_family.setdefault(fam, []).append(cid)
    rng = random.Random(seed)
    # The trial capture is the development capture of its own family.
    dev = {trial_capture}
    # For every other family, draw one capture at random (seeded). Families and captures are sorted first,
    # so the draw is reproducible.
    for fam in sorted(by_family):
        if fam == family_of[trial_capture]:
            continue
        caps = sorted(by_family[fam])
        # Single-technique families draw from outside the check-set sample; the LSASS family draws from all
        # of its campaigns.
        pool = caps if fam == LSASS else [c for c in caps if c not in check_sample]
        if not pool:
            raise ValueError(f"no eligible development capture in family {fam}")
        dev.add(rng.choice(pool))
    return {cid: ("dev" if cid in dev else "test") for cid in sorted(family_of)}
