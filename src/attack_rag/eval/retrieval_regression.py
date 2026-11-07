"""Paired evidence changes, not accuracy estimates or policy-adoption decisions."""


def compare_evidence(before, after):
    result = {}
    for name in ("reference_event_ids_hit", "reference_event_ids_complete"):
        old, new = set(before[name]), set(after[name])
        result[name] = {"gained": sorted(new-old), "lost": sorted(old-new)}
    old = {name for name, hit in before["evidence_probes"].items() if hit}
    new = {name for name, hit in after["evidence_probes"].items() if hit}
    result["probes"] = {"gained": sorted(new-old), "lost": sorted(old-new)}
    # A case may have BOTH gains and losses; don't hide mixed cases in an average.
    result["has_gain"] = any(value["gained"] for value in result.values())
    result["has_loss"] = any(value["lost"] for value in result.values() if isinstance(value, dict))
    return result
