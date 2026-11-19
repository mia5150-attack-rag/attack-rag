"""Role in the study: part of building the evaluation queries. It prepares the workbook with which a team
member who does not write queries checked the decoy exclusions and the incident anchors by hand (D25, D32).

Build the human spot-check workbook for the LLM-assisted decoy exclusions and incident anchors.

Seeded sample: 10 captures (2 LSASS campaigns, 8 single-technique). For each, every "present" and
"unsure" judgement plus up to 5 "absent" judgements that the second pass resolved from "unsure"
(the riskier direction), and all 21 incident anchors. Writes
data/labels/otrf/spot_check/spot_check_v1.xlsx. Prints counts only. Not for the query writer.
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

SEED = 5150
L = Path("data/labels/otrf")
pool = {r["technique_id"]: r for r in csv.DictReader(open(L / "decoy_pool.csv", newline="", encoding="utf-8"))}
sel = list(csv.DictReader(open(L / "SELECTION.csv", newline="", encoding="utf-8")))
rng = random.Random(SEED)
lsass = sorted(r["capture_id"] for r in sel if r["family"] == "LSASS-compound")
atomic = sorted(r["capture_id"] for r in sel if r["family"] != "LSASS-compound")
sample = rng.sample(lsass, 2) + rng.sample(atomic, 8)

rows = []
for cid in sample:
    d = json.load(open(L / "exclusions" / "pass2" / f"{cid}.json"))
    res = {x["id"]: x for x in d.get("resolved", [])}
    for x in d["present"]:
        rows.append([cid, x["id"], pool[x["id"]]["name"], "present", " ".join(x.get("refs", [])), x.get("note", "")])
    for x in d["unsure"]:
        rows.append([cid, x["id"], pool[x["id"]]["name"], "unsure", "", x.get("note", "")])
    flipped = sorted(t for t in d["absent"] if res.get(t, {}).get("to") == "absent")
    for t in rng.sample(flipped, min(5, len(flipped))):
        rows.append([cid, t, pool[t]["name"], "absent (resolved in pass 2)",
                     "searched: " + "; ".join(res[t].get("searches", [])), ""])

anchors = list(csv.DictReader(open(L / "incident_anchors.csv", newline="", encoding="utf-8")))

wb = Workbook()
g = wb.active
g.title = "Guide"
guide = [
    ("Spot check of LLM-assisted decoy exclusions and incident anchors", True),
    ("Who: Michael or Xin. Not Michel: he writes the evaluation queries and must not see capture content.", False),
    ("Tools: python scripts/search_capture.py <capture_id> '<regex>' shows the raw events; refs point to file#member:line.", False),
    ("Exclusions sheet: for each row, check the judgement against the cited events or the listed searches.", False),
    ("  present: does a cited event show this technique happening as part of the attack? Agree / Disagree.", False),
    ("  absent: search for the evidence the technique would leave (see decoy_pool.csv). Disagree if you find it.", False),
    ("  unsure: say present or absent if you can tell; otherwise Agree (it stays excluded).", False),
    ("Anchors sheet: check each value follows its rule (prompts/incident_anchors/v0001.md). Agree / Disagree.", False),
    ("A wrong 'present' is harmless (one fewer decoy). A wrong 'absent' matters: record every one.", False),
    (f"Sample: seed {SEED}; 2 LSASS campaigns and 8 single-technique captures.", False),
]
g.column_dimensions["A"].width = 130
for text, bold in guide:
    g.append([text])
    g.cell(row=g.max_row, column=1).font = Font(name="Arial", bold=bold)

head = PatternFill("solid", fgColor="1F3864")
inp = PatternFill("solid", fgColor="FFF2CC")


def sheet(name, headers, data, widths):
    ws = wb.create_sheet(name)
    ws.append(headers + ["Verdict", "Comment"])
    for c, w in zip(ws[1], widths + [12, 50]):
        c.font = Font(name="Arial", bold=True, color="FFFFFF")
        c.fill = head
        ws.column_dimensions[c.column_letter].width = w
    for r in data:
        ws.append(r + ["", ""])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.font = Font(name="Arial")
            c.alignment = Alignment(wrap_text=True, vertical="top")
        row[-2].fill = inp
        row[-1].fill = inp
    dv = DataValidation(type="list", formula1='"Agree,Disagree"', allow_blank=True)
    ws.add_data_validation(dv)
    col = ws.cell(row=1, column=len(headers) + 1).column_letter
    dv.add(f"{col}2:{col}{len(data) + 1}")
    ws.freeze_panes = "A2"


sheet("Exclusions", ["Capture", "Technique", "Name", "Judgement", "Evidence or searches", "Note"], rows,
      [22, 11, 28, 22, 60, 50])
sheet("Anchors", ["Capture", "Anchor type", "Value", "Source field", "Refs", "Note"],
      [[a["capture_id"], a["anchor_type"], a["value"], a["source_field"], a["refs"], a["note"]] for a in anchors],
      [22, 12, 30, 14, 60, 50])
out = L / "spot_check"
out.mkdir(exist_ok=True)
wb.save(out / "spot_check_v1.xlsx")
print(f"sampled captures: {len(sample)}; exclusion rows: {len(rows)}; anchor rows: {len(anchors)}")
