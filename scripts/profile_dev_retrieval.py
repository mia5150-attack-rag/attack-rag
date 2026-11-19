"""Role in the study: a diagnostic from the retrieval work on the development captures. It profiles structural
features of the captures that bear on retrieval. Tooling; it produces no reported number.

Stream structural retrieval-risk profiles for the frozen dev captures only.

Private diagnostics, not relevance gold or attribution scores. No model/index/gold
labels are read. Query anchors come only from published dev question text.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time

from attack_rag.ingest.chunk import read_cleaned_events, chunk_cleaned_event
from attack_rag.ingest.index_runtime import development_capture_ids, git_state
from attack_rag.retrieval.related_events import GUID_FIELDS, normalize_guid
from validate_dev_retrieval import digest

PID_FIELDS = ("ProcessId", "ProcessID", "NewProcessId", "SourceProcessId", "TargetProcessId",
              "CallerProcessId", "ClientProcessId")


def pid_number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if not isinstance(value, str) or len(value.strip()) > 16:
        return None
    text = value.strip()
    if re.fullmatch(r"0[xX][0-9a-fA-F]+", text):
        return int(text, 16)
    return int(text) if re.fullmatch(r"[0-9]+", text) else None


def query_anchors(questions):
    anchors = []
    for q in questions:
        if q["use"] != "incident":
            continue
        for clock in re.findall(r"\b([0-9]{2}:[0-9]{2}:[0-9]{2}) UTC", q["text"]):
            anchors.append({"query_id": q["query_id"], "kind": "clock", "value": clock})
        for pid in re.findall(r"process ID (0[xX][0-9a-fA-F]+|[0-9]+)", q["text"], re.I):
            anchors.append({"query_id": q["query_id"], "kind": "pid", "value": pid})
        for account in re.findall(r"account ([\w.-]+)", q["text"], re.I):
            anchors.append({"query_id": q["query_id"], "kind": "account", "value": account})
    return anchors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    summary = {"status": "running", "started_at": datetime.now(timezone.utc).isoformat(),
               **git_state(), "gpu_hours": 0, "platform": "local", "reported_result": False,
               "captures": [], "script_sha256": digest(__file__),
               "queries_sha256": digest("data/eval/queries/v0002_queries.jsonl"),
               "split_sha256": digest("data/eval/splits/split_v1.csv"),
               "guid_rules_sha256": digest("src/attack_rag/retrieval/related_events.py")}
    def save():
        summary["wall_seconds"] = round(time.monotonic()-started, 3)
        (args.output_dir/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    save()
    try:
        dev = development_capture_ids(Path("data/eval/splits/split_v1.csv"))
        questions = [json.loads(line) for line in Path("data/eval/queries/v0002_queries.jsonl").read_text().splitlines()]
        questions = [q for q in questions if q["capture_id"] in dev]
        manifest = json.loads(Path("data/processed/cleaned_index/ddbca0056d8933f4/manifest.json").read_text())
        for capture in dev:
            path = Path("data/processed/otrf")/f"{capture}.jsonl"
            sha = digest(path)
            if sha != manifest["sources"][str(path)]:
                raise ValueError("Source differs from completed full-index manifest")
            qs = [q for q in questions if q["capture_id"]==capture]
            anchors = [{**a,"matched_events":0,"field_counts":{},"examples":[]} for a in query_anchors(qs)]
            hosts, sources, events, time_fields, zones, pid_formats = (Counter() for _ in range(6))
            large_fields = Counter()
            counts = Counter()
            for row in read_cleaned_events(path):
                if row["capture_id"] != capture:
                    raise ValueError("Capture mismatch")
                chunk = chunk_cleaned_event(row)
                e,c = row["event"],row["canonical"]
                counts["events"] += 1
                hosts[str(c.get("host"))] += 1
                sources[str(c.get("log_source"))] += 1
                events[str(c.get("event_id"))] += 1
                time_fields[str(c.get("timestamp_field"))] += 1
                zones[str(c.get("timezone_status"))] += 1
                if c.get("host") and any(normalize_guid(e.get(k)) for k in GUID_FIELDS):
                    counts["guid_link_eligible"] += 1
                if len(chunk.text)>1800:
                    counts["formatted_over_1800_chars"] += 1
                for key in ("ScriptBlockText","Payload","ContextInfo","CallTrace","CommandLine"):
                    value=e.get(key)
                    if isinstance(value,str):
                        large_fields[key] += len(value)
                        if len(value)>4000:
                            counts[f"{key}_over_4000_chars"] += 1
                for key in PID_FIELDS:
                    if key in e and pid_number(e[key]) is not None:
                        fmt="hex" if isinstance(e[key],str) and e[key].strip().lower().startswith("0x") else "decimal"
                        pid_formats[fmt] += 1
                for anchor in anchors:
                    matches=[]
                    if anchor["kind"]=="clock":
                        for key in ("TimeCreated","UtcTime","CreationUtcTime"):
                            if anchor["value"] in str(e.get(key,"")):
                                matches.append(key)
                        if anchor["value"] in str(c.get("timestamp","")):
                            matches.append("canonical.timestamp")
                    elif anchor["kind"]=="pid":
                        for key in PID_FIELDS:
                            if pid_number(e.get(key))==pid_number(anchor["value"]):
                                matches.append(key)
                    else:
                        for key in ("User","SubjectUserName","TargetUserName","AccountName","UserName"):
                            if anchor["value"].casefold() in str(e.get(key,"")).casefold():
                                matches.append(key)
                    if matches:
                        anchor["matched_events"] += 1
                        for key in matches:
                            anchor["field_counts"][key]=anchor["field_counts"].get(key,0)+1
                        if len(anchor["examples"])<3:
                            anchor["examples"].append({"event_key":row["event_key"],"source":row["source"],
                                "canonical":c,"matched_fields":matches,
                                "values":{k:e.get(k) for k in (*PID_FIELDS,"TimeCreated","UtcTime") if k in e}})
            summary["captures"].append({"capture_id":capture,"source_sha256":sha,**counts,
                "hosts":dict(hosts),"sources":dict(sources),"event_types":dict(events),
                "timestamp_fields":dict(time_fields),"timezone_status":dict(zones),
                "pid_field_value_formats":dict(pid_formats),"long_field_total_chars":dict(large_fields),
                "queries_by_use":dict(Counter(q["use"] for q in qs)),"incident_anchor_checks":anchors})
            save()
            print(f"Profiled development capture {len(summary['captures'])}/7; {counts['events']} events",flush=True)
        summary.update(status="completed",caveat="Structural risk profile; anchors are literal/numeric diagnostics, not relevance gold. No retrieval/accuracy pass implied.")
    except BaseException as error:
        summary.update(status="failed",error=str(error))
        raise
    finally:
        save()


if __name__=="__main__":
    main()
