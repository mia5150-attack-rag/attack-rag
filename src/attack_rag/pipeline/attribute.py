"""Reading the model's answer: turn its text into (technique ID, technique name) items (D8).

Where it fits. Both model conditions (no-retrieval and RAG) end with this step. It only reads what the model
wrote. Checking the IDs against ATT&CK and building the final set happens later, at scoring time, in
eval/resolve.py, identically for every condition.

Behaviour and limits are documented in docs/ANSWER_PARSING.md.
Terms are defined in docs/GLOSSARY.md.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..schemas import AnswerItem

# The pattern of a technique ID: "T", four digits, and an optional dotted tail. The tail is kept whole, so a
# malformed "T1003.1" stays malformed and the scorer (eval/resolve.py) rejects it. It is never cut down to a
# valid parent ID.
_ID = r"T\d{4}(?:\.\d+)?"
# One answer line: optional bullet, numbering or markup, then the ID at the start of the line, then the rest
# of the line (the name).
_LINE = re.compile(rf"^[\s>*_`#\-•–—]*(?:\d{{1,2}}[.)]\s+)?[*_`\s\[(]*({_ID})\b[*_`\s\])]*(.*)$", re.I)
# Characters stripped from both ends of a name.
_TRIM = " \t:|-–—,;.*_`\"'"
# Field names accepted when the model answers in JSON: for the ID, for the name, and for the list that holds
# the items.
_ID_KEYS = ("technique_id", "id", "attack_id")
_NAME_KEYS = ("technique_name", "name", "technique")
_LIST_KEYS = ("techniques", "answer", "items", "predictions")
# Code-fence markers (three backticks), removed before reading.
_FENCE = re.compile(r"```[a-zA-Z]*\n?|```")


def _clean_name(raw: str) -> str | None:
    """Tidy a technique name: strip surrounding punctuation and one pair of enclosing brackets. Returns None
    when nothing is left.
    """
    s = raw.strip(_TRIM).strip()
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1].strip(_TRIM).strip()
    return s or None


def _from_line(line: str) -> AnswerItem | None:
    """Read one text line as an item. Returns None when the line does not start with a technique ID."""
    m = _LINE.match(line)
    if not m:
        return None
    return AnswerItem(technique_id=m.group(1), name=_clean_name(m.group(2)))


def _str(v: Any) -> str | None:
    """The value as stripped text, or None when it is empty or not text."""
    return v.strip() or None if isinstance(v, str) else None


def _from_json_element(el: Any) -> AnswerItem | None:
    """Read one JSON element as an item. A text element is read like a line. An object needs an ID field, a
    name field or both.
    """
    if isinstance(el, str):
        return _from_line(el)
    if isinstance(el, dict):
        tid = next((_str(el[k]) for k in _ID_KEYS if k in el and _str(el[k])), None)
        name = next((_str(el[k]) for k in _NAME_KEYS if k in el and _str(el[k])), None)
        if tid or name:
            return AnswerItem(technique_id=tid, name=name)
    return None


def _items_from_json(obj: Any) -> list[AnswerItem]:
    """Read the items from a parsed JSON value: a list of elements, an object holding such a list, or a single
    object.
    """
    if isinstance(obj, dict):
        for k in _LIST_KEYS:
            if isinstance(obj.get(k), list):
                return _items_from_json(obj[k])
        one = _from_json_element(obj)
        return [one] if one else []
    if isinstance(obj, list):
        return [i for i in map(_from_json_element, obj) if i is not None]
    return []


def _json_items(text: str) -> list[AnswerItem]:
    """Find the first JSON value in the text that yields at least one item.

    The model may write prose before or after the JSON, so every opening bracket or brace is tried as a
    possible start.
    """
    dec = json.JSONDecoder()
    for m in re.finditer(r"[\[{]", text):
        try:
            obj, _ = dec.raw_decode(text, m.start())
        except ValueError:
            continue
        items = _items_from_json(obj)
        if items:
            return items
    return []


def parse_answer_items(model_output: str) -> tuple[AnswerItem, ...]:
    """Extract the (technique ID, technique name) pairs from the model's text.

    D8 (proposed 2026-11-08): this function only extracts. It does not check IDs against ATT&CK, map revoked
    IDs, look names up or remove duplicates; eval/resolve.py does that at scoring time, identically for every
    condition (D7, D12), and counts what it drops. Do not import from attack_rag.eval here (the eval package is the
    only reader of labels).

    Two syntaxes are accepted, so the prompt owners can pick either:
      1. JSON: a list of objects, or an object holding such a list under "techniques", "answer", "items" or
         "predictions". Object keys: "technique_id" | "id" | "attack_id" and "technique_name" | "name" |
         "technique". Either key may be missing. JSON inside a code fence or after prose is found.
      2. Lines: one pair per line with the ID first, for example
             T1003.001 | OS Credential Dumping: LSASS Memory
             - T1003.001: OS Credential Dumping: LSASS Memory
             1. **T1003.001** (OS Credential Dumping: LSASS Memory)
         The ID must start the line (after a bullet, number or markup). IDs inside sentences are ignored, and
         so are lines with a name but no ID; use JSON when an item may lack an ID.
    JSON is tried first; the line reader runs only when no JSON item is found. Everything is kept as written
    (an ID such as "T1003.1" is not repaired). Anything else, including empty text, returns an empty tuple.
    Names are cut at the line end, so keep explanations off the pair lines in the prompt.
    """
    if not isinstance(model_output, str):
        raise TypeError("model_output must be a string")
    # Step 1. Remove code-fence markers.
    text = _FENCE.sub("\n", model_output)
    # Step 2. Try JSON first.
    items = _json_items(text)
    # Step 3. If no JSON item was found, read the text line by line.
    if not items:
        items = [i for i in map(_from_line, text.splitlines()) if i is not None]
    return tuple(items)
