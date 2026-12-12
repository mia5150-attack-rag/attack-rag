"""Comparing the evidence found by two retrieval settings on the same query. Used in the retrieval experiments
on the development captures (docs/RETRIEVAL_IMPROVEMENT_LOG.md).

It reports what was gained and what was lost, case by case. It does not estimate accuracy and does not
decide whether a setting is adopted.
"""


def compare_evidence(before, after):
    """List the reference evidence gained and lost when moving from one retrieval result to another.

    `before` and `after` describe the evidence selected within the context budget.
    A reference event is "hit" if at least one of its chunks was selected; it is
    "complete" if all of its indexed sibling chunks were selected. Neither means
    that the model detected the attack. An evidence probe is a named reference
    field check: it succeeds when the selected chunks' source spans cover that
    field's entire reference span (compare_dev_retrieval.evaluate and
    audit_reference_fields.field_coverage), not merely when its event is hit.
    This function compares the supplied event-ID lists and probe booleans; it
    does not inspect logs, run the probes or call a language model itself.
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
