"""Role in the study: a contamination check (D22). It lists the captures whose host and account names occur in
one technique family only, so results can be reported with and without them.

List captures whose host and account names occur only within one technique family (D22 sensitivity).

A name that appears in captures of several families identifies the OTRF lab, not a technique. A name
confined to one family's captures is a family cue, and possibly a recall cue if public write-ups link
it to its technique. Main results are reported with and without these captures (D22).

Main hosts: Hostname values (domain suffix dropped) in at least 1% of a capture's events. Main
accounts: non-built-in account names (user fields, domain prefix dropped) in at least 1% of the events
that carry an account. A capture is listed when all its main hosts, or all its main accounts, occur
only within its family. Writes data/labels/otrf/name_specific_captures.csv (capture IDs only) and
prints pooled counts. The file identifies captures and is derived from labels, so the query writer
does not open it (D6).

Usage, from the repository root:  python scripts/name_family_check.py
"""
from __future__ import annotations

import csv
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

RAW = Path("data/raw/otrf")
LAB = Path("data/labels/otrf")
# A name is a main name of a capture when it occurs in at least this share of the capture's events.
# USER_FIELDS are the event fields that carry an account name. BUILTIN matches Windows system and machine
# accounts, which are left out.
MIN_SHARE = 0.01
USER_FIELDS = ("User", "SubjectUserName", "TargetUserName", "AccountName", "SamAccountName", "UserName")
BUILTIN = re.compile(r"^(system|local service|network service|anonymous logon|-|dwm-\d+|umfd-\d+|"
                     r"font driver host|window manager|iusr|.*\$)$")


def names(files: list[str]) -> tuple[set[str], set[str]]:
    """The main host names and main account names of one capture.

    Host names lose their domain suffix; account names lose their domain prefix. The share for accounts is
    taken over the events that carry an account.
    """
    hosts: Counter[str] = Counter()
    accounts: Counter[str] = Counter()
    with_account = 0
    for f in files:
        with zipfile.ZipFile(RAW / f) as z:
            for m in z.infolist():
                for line in z.read(m).decode("utf-8-sig", errors="replace").splitlines():
                    try:
                        e = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(e, dict):
                        continue
                    if e.get("Hostname"):
                        hosts[str(e["Hostname"]).split(".")[0].upper()] += 1
                    seen = set()
                    for k in USER_FIELDS:
                        v = e.get(k)
                        if isinstance(v, str) and v.strip():
                            a = v.split("\\")[-1].strip().lower()
                            if a and not BUILTIN.match(a) and not a.startswith("nt authority"):
                                seen.add(a)
                    with_account += bool(seen)
                    accounts.update(seen)
    h_total = sum(hosts.values())
    main_h = {h for h, n in hosts.items() if n >= MIN_SHARE * h_total}
    main_a = {a for a, n in accounts.items() if n >= MIN_SHARE * with_account}
    return main_h, main_a


def specific(per_capture: dict[str, set[str]], family: dict[str, str]) -> tuple[set[str], dict[str, set[str]]]:
    """The captures whose names all occur within one family.

    per_capture maps each capture to its main names, and family maps each capture to its technique family.
    Returns the listed captures and, for the report, the captures in which each name occurs.
    """
    captures_of: dict[str, set[str]] = defaultdict(set)
    for cid, ns in per_capture.items():
        for n in ns:
            captures_of[n].add(cid)
    fams = {n: {family[c] for c in cs} for n, cs in captures_of.items()}
    out = {cid for cid, ns in per_capture.items() if ns and all(len(fams[n]) == 1 for n in ns)}
    return out, captures_of


def report(kind: str, captures_of: dict[str, set[str]], family: dict[str, str], listed: set[str], n: int) -> None:
    """Print pooled counts for hosts or accounts: how many names, how many captures and families each name
    spans, and how many captures are listed. No capture ID is printed.
    """
    print(f"{kind}: {len(captures_of)} distinct main names")
    print("  captures per name:", sorted((len(v) for v in captures_of.values()), reverse=True))
    print("  families per name:", sorted((len({family[c] for c in v}) for v in captures_of.values()), reverse=True))
    print(f"  captures whose {kind} all occur within one family: {len(listed)} of {n}")


def main() -> None:
    """Find the main names of every capture, write the list of name-specific captures, and print pooled counts."""
    # Step 1. Read each capture's family and its archive files.
    with open(LAB / "SELECTION.csv", encoding="utf-8") as fh:
        family = {r["capture_id"]: r["family"] for r in csv.DictReader(fh)}
    files: dict[str, list[str]] = defaultdict(list)
    with open(RAW / "MANIFEST.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            files[r["capture_id"]].append(r["file"])
    # Step 2. Find the main names, then list a capture when all its main hosts, or all its main accounts,
    # stay within its family.
    found = {cid: names(fs) for cid, fs in files.items()}
    host_list, hosts_of = specific({c: v[0] for c, v in found.items()}, family)
    acct_list, accts_of = specific({c: v[1] for c, v in found.items()}, family)
    listed = sorted(host_list | acct_list)
    # Step 3. Write the list. The scoring step uses it to report results with and without these captures.
    with open(LAB / "name_specific_captures.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["capture_id", "host_specific", "account_specific"])
        w.writerows([c, int(c in host_list), int(c in acct_list)] for c in listed)
    report("hosts", hosts_of, family, host_list, len(found))
    report("accounts", accts_of, family, acct_list, len(found))
    # Step 4. Report how many LSASS campaigns are on the list, and whether the accounts used as incident
    # anchors occur outside the campaigns.
    camp = {c for c, f in family.items() if f == "LSASS-compound"}
    print(f"listed (hosts or accounts): {len(listed)} of {len(found)}; "
          f"LSASS campaigns among them: {len(camp & set(listed))} of {len(camp)}")
    with open(LAB / "incident_anchors.csv", encoding="utf-8") as fh:
        users = [r["value"].split("\\")[-1].strip().lower() for r in csv.DictReader(fh) if r["anchor_type"] == "user"]
    print("user anchors, captures where the account is a main account:",
          sorted((len(accts_of.get(u, ())) for u in users), reverse=True),
          "| outside the campaigns:", sum(bool(accts_of.get(u, set()) - camp) for u in users))


if __name__ == "__main__":
    main()
