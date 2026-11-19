"""Comparing the evidence found by two retrieval settings on the same query. Used in the retrieval experiments
on the development captures (docs/RETRIEVAL_IMPROVEMENT_LOG.md).

It reports what was gained and what was lost, case by case. It does not estimate accuracy and does not
decide whether a setting is adopted.
"""


def compare_evidence(before, after):
    """List the reference evidence gained and lost when moving from one retrieval result to another.

    `before` and `after` each describe one result: the reference events it hit, the reference events it
    covered completely, and the outcome of each evidence probe. Author to confirm: the exact meaning of
    "hit", "complete" and "probe" is defined in the experiment protocol and should be stated here.
    """
    result = {}
    # For the two lists of reference events: which were gained, which were lost.
    for name in ("reference_event_ids_hit", "reference_event_ids_complete"):
        old, new = set(before[name]), set(after[name])
        result[name] = {"gained": sorted(new-old), "lost": sorted(old-new)}
    # The same for the evidence probes that succeeded.
    old = {name for name, hit in before["evidence_probes"].items() if hit}
    new = {name for name, hit in after["evidence_probes"].items() if hit}
    result["probes"] = {"gained": sorted(new-old), "lost": sorted(old-new)}
    # One case can have both gains and losses. Both flags are kept, so mixed cases are not hidden in an
    # average.
    result["has_gain"] = any(value["gained"] for value in result.values())
    result["has_loss"] = any(value["lost"] for value in result.values() if isinstance(value, dict))
    return result
