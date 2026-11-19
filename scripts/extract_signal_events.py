"""Role in the study: part of building the evaluation queries. It extracts the events that the LLM-assisted
review read to decide which techniques may be offered as decoys for each capture, and to choose the incident
anchors (D32, D25; docs/DECOY_EXCLUSION.md).

Extract high-signal events per capture for the decoy-exclusion and anchor passes.

Writes one text file per capture to data/processed/evidence/<capture_id>.txt (git-ignored).
Each line cites its source as <file>#<member>:<line>. Repeated identical summaries are collapsed
with a count and the first line reference. Output shows capture content: the person who writes
the evaluation queries must not run this script or open its output (D6, D25).

Usage, from the repository root:  python scripts/extract_signal_events.py [capture_id ...]
"""
from __future__ import annotations

import csv
import json
import sys
import zipfile
from collections import OrderedDict, defaultdict
from pathlib import Path

RAW = Path("data/raw/otrf")
OUT = Path("data/processed/evidence")
CAPS = {"process_creation": 300, "powershell": 120, "powershell_host": 40, "registry": 120, "process_access": 80,
        "file_created": 150}
CAP = 100  # default unique entries kept per section; the rest are counted
REG_KEYS = ("\\services\\", "\\control\\lsa", "\\sam\\", "\\security\\", "minint", "eventlog", "\\run",
            "firewall", "\\wbem", "\\audit", "wdigest", "\\image file execution options")
FILE_EXT = (".exe", ".dll", ".ps1", ".bat", ".cmd", ".vbs", ".js", ".hta", ".sct", ".dmp", ".dit", ".hiv", ".sav",
            ".chm", ".cpl", ".inf", ".xll", ".zip", ".txt", ".evtx")
WRITE_OR_THREAD = 0x20 | 0x2 | 0x800  # PROCESS_VM_WRITE, PROCESS_CREATE_THREAD, PROCESS_SUSPEND_RESUME

SYSMON = "Microsoft-Windows-Sysmon/Operational"


def g(e, *keys):
    for k in keys:
        v = e.get(k)
        if v not in (None, "", "-"):
            return str(v)
    return ""


def short(s: str, n: int = 600) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n] + " ..."


def section_of(e):
    """Return (section, summary) for a high-signal event, or None."""
    ch, eid = (e.get("Channel") or "").lower(), e.get("EventID")
    t = g(e, "UtcTime", "TimeCreated", "@timestamp")
    if ch == SYSMON.lower():
        if eid == 1:
            return "process_creation", (f"{t} host={g(e,'Hostname')} user={g(e,'User')} pid={g(e,'ProcessId')} "
                                        f"image={g(e,'Image')} parent={g(e,'ParentImage')} ppid={g(e,'ParentProcessId')} "
                                        f"cmd={short(g(e,'CommandLine'), 400)}")
        if eid == 3:
            return "network", (f"image={g(e,'Image')} user={g(e,'User')} -> {g(e,'DestinationIp')}:{g(e,'DestinationPort')} "
                               f"({g(e,'DestinationHostname')}) initiated={g(e,'Initiated')}")
        if eid == 8:
            return "remote_thread", f"{t} source={g(e,'SourceImage')} pid={g(e,'SourceProcessId')} target={g(e,'TargetImage')} start={g(e,'StartModule','StartAddress')}"
        if eid == 10:
            tgt = g(e, "TargetImage").lower()
            if tgt.endswith("lsass.exe"):
                sec = "lsass_access"
            else:
                try:
                    mask = int(g(e, "GrantedAccess") or "0", 16)
                except ValueError:
                    mask = 0
                if not mask & WRITE_OR_THREAD:
                    return None
                sec = "process_access"
            return sec, f"source={g(e,'SourceImage')} target={g(e,'TargetImage')} access={g(e,'GrantedAccess')} calltrace={short(g(e,'CallTrace'), 200)}"
        if eid == 11:
            if not g(e, "TargetFilename").lower().endswith(FILE_EXT):
                return None
            return "file_created", f"image={g(e,'Image')} file={g(e,'TargetFilename')}"
        if eid in (12, 13, 14):
            if not any(k in g(e, "TargetObject").lower() for k in REG_KEYS):
                return None
            return "registry", f"image={g(e,'Image')} type={g(e,'EventType')} key={g(e,'TargetObject')} details={short(g(e,'Details'), 150)}"
        if eid in (17, 18):
            return "named_pipe", f"image={g(e,'Image')} pipe={g(e,'PipeName')}"
        if eid in (19, 20, 21):
            return "wmi_subscription", f"{t} {short(json.dumps({k: e[k] for k in e if k in ('Operation','Name','Query','Destination','Consumer','Filter','User')}), 400)}"
        if eid == 7:
            img = g(e, "ImageLoaded").lower()
            if not img.startswith(("c:\\windows\\system32\\", "c:\\windows\\syswow64\\", "c:\\windows\\winsxs\\",
                                   "c:\\windows\\microsoft.net\\", "c:\\program files")):
                return "unusual_dll_load", f"image={g(e,'Image')} loaded={g(e,'ImageLoaded')} signed={g(e,'Signed')}"
        return None
    if ch == "security":
        if eid == 4688:
            return "process_creation", (f"{t} host={g(e,'Hostname')} user={g(e,'SubjectUserName')} pid={g(e,'NewProcessId')} "
                                        f"image={g(e,'NewProcessName')} parent={g(e,'ParentProcessName')} "
                                        f"cmd={short(g(e,'CommandLine'))}")
        if eid == 4624:
            return "logon", f"type={g(e,'LogonType')} user={g(e,'TargetDomainName')}\\{g(e,'TargetUserName')} from={g(e,'IpAddress')} process={g(e,'ProcessName')}"
        if eid in (5140, 5145):
            return "share_access", f"user={g(e,'SubjectUserName')} share={g(e,'ShareName')} target={g(e,'RelativeTargetName')} from={g(e,'IpAddress')}"
        if eid == 4662:
            return "directory_access", f"user={g(e,'SubjectUserName')} properties={short(g(e,'Properties'), 300)} access={g(e,'AccessMask')}"
        if eid in (4697, 4698, 4699, 4702):
            return "service_or_task", f"{t} event={eid} user={g(e,'SubjectUserName')} {short(g(e,'ServiceName','TaskName'))} {short(g(e,'ServiceFileName','TaskContent'), 300)}"
        if eid in (4719, 4907, 4904, 4905, 1102):
            return "audit_or_log_change", f"{t} event={eid} user={g(e,'SubjectUserName')} {short(g(e,'SubcategoryGuid','AuditPolicyChanges','ObjectName'), 200)}"
        if eid in (4656, 4663) and any(k in g(e, "ObjectName").lower() for k in ("\\sam", "\\security", "ntds", "lsass")):
            return "sensitive_object_access", f"user={g(e,'SubjectUserName')} process={g(e,'ProcessName')} object={g(e,'ObjectName')} access={short(g(e,'AccessList'), 100)}"
        return None
    if ch == "microsoft-windows-powershell/operational" and eid in (4103, 4104):
        return "powershell", short(g(e, "ScriptBlockText", "Payload", "ContextInfo", "Message"), 500)
    if ch == "windows powershell" and eid in (400, 403, 800):
        return "powershell_host", short(g(e, "HostApplication", "Message"), 200)
    if ch == "system" and eid in (7045, 7036, 7040, 104):
        return "service_or_task", f"{t} event={eid} {short(g(e,'ServiceName','param1','Message'), 300)}"
    if ch == "microsoft-windows-wmi-activity/operational":
        return "wmi_activity", short(g(e, "Operation", "Message"), 300)
    if eid == 1102 or (ch == "security" and eid == 1100):
        return "audit_or_log_change", f"{t} event={eid} log cleared or service shut down"
    return None


def main() -> None:
    wanted = set(sys.argv[1:])
    manifest = list(csv.DictReader(open(RAW / "MANIFEST.csv", newline="", encoding="utf-8")))
    files = defaultdict(list)
    for r in manifest:
        files[r["capture_id"]].append(r["file"])
    OUT.mkdir(parents=True, exist_ok=True)
    for cid, fl in files.items():
        if wanted and cid not in wanted:
            continue
        sections: dict[str, OrderedDict] = defaultdict(OrderedDict)
        total = bad = 0
        for f in fl:
            with zipfile.ZipFile(RAW / f) as z:
                for m in z.infolist():
                    text = z.read(m).decode("utf-8-sig", errors="replace")
                    for i, line in enumerate(text.splitlines(), 1):
                        total += 1
                        try:
                            e = json.loads(line)
                        except json.JSONDecodeError:
                            bad += 1
                            continue
                        if not isinstance(e, dict):
                            continue
                        hit = section_of(e)
                        if not hit:
                            continue
                        sec, summary = hit
                        d = sections[sec]
                        ref = f"{Path(f).name}#{m.filename}:{i}"
                        if summary in d:
                            d[summary][1] += 1
                        else:
                            d[summary] = [ref, 1]
        with open(OUT / f"{cid}.txt", "w", encoding="utf-8") as out:
            out.write(f"# capture {cid}: {total} events read, {bad} unreadable lines\n")
            for sec in sorted(sections):
                d = sections[sec]
                out.write(f"\n## {sec} ({len(d)} unique)\n")
                for k, (summary, (ref, n)) in enumerate(d.items()):
                    cap = CAPS.get(sec, CAP)
                    if k >= cap:
                        out.write(f"... {len(d) - cap} more unique entries not shown\n")
                        break
                    out.write(f"[{ref}] x{n} {summary}\n")
        print(f"{cid}: {total} events -> {sum(len(d) for d in sections.values())} unique signal entries")


if __name__ == "__main__":
    main()
