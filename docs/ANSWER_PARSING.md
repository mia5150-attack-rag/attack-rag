# Answer parsing and technique resolution (D8)

Written 2026-11-08. Status: proposed in D8, adopted on Mon 9 Nov unless Xin or Michael objects. The parser and the
resolver were drafted with an AI assistant and tested on synthetic inputs only.

## Where it sits

```text
model text -> parse_answer_items -> (ID, name) pairs -> resolve_answer -> final ID set -> metrics
              pipeline/attribute.py    schemas.AnswerItem   eval/resolve.py
```

The parser belongs to the generation side and the resolver to the scoring side. The parser does not import
`attack_rag.eval`, the only package that reads labels. `TriageResult.answer_items` carries the pairs;
`predicted_techniques` is not scored.

## What the parser does (`parse_answer_items`)

Extracts (ID, name) pairs from the model's text and keeps them exactly as written. It does not check an ID against
ATT&CK, map a revoked ID, look a name up, repair a malformed ID or remove duplicates. Those steps belong to
`resolve_answer`, which also counts what it drops, so the same rule applies to every arm (D7, D12).

JSON is tried first. The line reader runs only when JSON yields no item.

| Syntax | Accepted forms |
| --- | --- |
| JSON | A list of objects, or an object holding that list under `techniques`, `answer`, `items` or `predictions`. ID keys: `technique_id`, `id`, `attack_id`. Name keys: `technique_name`, `name`, `technique`. Either key may be missing. A list element may also be a string, read as one line. JSON inside a code fence or after prose is found. |
| Lines | One pair per line, ID first, after an optional bullet, number or markup. Examples: `T1003.001 \| OS Credential Dumping: LSASS Memory`, `- T1003.001: ...`, `1. **T1003.001** (...)`. The ID is matched case-insensitively. |

An empty text, text without a pair, or broken JSON returns an empty tuple. A non-string input raises `TypeError`.

## Limits

### Development-run clarification (2026-11-24, Xin)

The real eight-answer pilot included one response with technique lines and a separate
`NONE` line. Preserve that raw response unchanged. In line mode, the current parser
keeps the technique pairs and ignores the standalone `NONE`; `NONE` does not clear
previously extracted items. A response containing only `NONE` yields no items.
This extraction rule applies identically to both arms; the resolver still determines
which extracted items become scored IDs. Extraction does not establish that the
response is semantically consistent or that its techniques are correct.

For the first full development run (48 questions across seven development captures,
two arms, 96 answers), retain `prompts/v0001.md` and the existing parser unchanged,
with 3,000 evidence tokens and a 512-token development answer cap. This is a
development configuration (D40 settled at 512 on Nov 24), not approval of the
remaining Stage 2 freeze settings.

Review all 96 raw outputs against parsed items and report mixed technique-plus-NONE
counts by arm (denominator 48 each), with capture/use-case breakdowns where useful.
Read the surrounding text privately to distinguish possible trailing "none of the
other candidates" usage from hedging or ruled-out lists; the parser cannot infer
intent. Do not manually correct outputs or count every empty parse as explicit NONE.
Record cap hits and incomplete answers separately.

After this review, either retain v0001 and this documented rule, or test a separately
versioned `prompts/v0002.md` clarification, such as "Do not write NONE if you listed
any technique", on development data before Stage 2. Preserve the original run and
compare both arms under the same changed configuration; never silently relabel the
first run or tune from held-out test outputs. Private review remains subject to D6.

### Full 96-answer development review (2026-11-26, Michael)

Across the full 25 Nov development run (`48` `v0002` development questions per arm, `96` answers total at `3,000` evidence tokens and `512` output-token cap):

- **Layout & parser agreement:** `96 of 96` answers (`48/48` no-retrieval, `48/48` RAG) follow the `Summary:` + `Techniques:` layout with no technique IDs in `Summary:`, and `96 of 96` re-parse identically via `parse_answer_items`. `0 of 96` answers hit the `512`-token cap (max `124` tokens no-retrieval, `102` RAG).
- **Standalone `NONE` vs. mixed `Techniques + NONE`:** Standalone `NONE` appears in `4 of 48` no-retrieval answers and `3 of 48` RAG answers (all on `advisory` queries), yielding empty parsed item lists. Mixed technique lines plus a trailing `NONE` occurs in `2 of 96` answers (`2.1%`): `1 of 48` in no-retrieval (`proactive`) and `1 of 48` in RAG (`advisory`). In both responses, `parse_answer_items` kept the technique lines and ignored the trailing `NONE`.
- **Summary vs. list tension:** In `10 of 96` answers (`7 of 48` no-retrieval, `3 of 48` RAG), `Summary:` states that no clear evidence of malicious activity is present in the provided log chunks while `Techniques:` still lists one or more `T#### | Name` lines instead of `NONE`.

1. **Line mode needs the ID at the start of the line.** An ID inside a sentence ("resembles T1059 usage") is ignored. This keeps
   summary prose from becoming answers. A model that explains itself in free text can yield no items.
2. **Line mode ignores a line with a name and no ID.** It cannot be told apart from prose. An answer that may lack an ID
   needs the JSON syntax.
3. **The name runs to the end of the line.** A trailing explanation becomes part of the name, so the exact-name match fails and
   the item survives only if its ID is valid. Keep explanations off the pair lines in the prompt.
4. **Names are cleaned only at the ends** (outer punctuation, quotes, markup and one pair of wrapping parentheses).
   Inner text is untouched, so a name with a typo or a paraphrase does not match.
5. **A malformed ID stays malformed.** `T1003.1` is kept as written and rejected by the resolver, which then tries the name.
   The parser does not cut it to `T1003`.
6. **Duplicates are kept** so the resolver can count them.
7. **Several JSON blocks:** the first block that yields an item wins. Text after it is not read.
8. **No semantic check.** The parser cannot tell a real finding from an item the model lists as ruled out, or from an
   example. The prompt must say that only the answer lines are scored.

## What the resolver does (`eval/resolve.py`)

The rule is in D8 point 2. In short: keep a valid ID (after the revoked-ID mapping, D32); otherwise accept an exact
normalised name match; otherwise drop and count. A valid ID with a name that points to another technique is kept and
counted as a mismatch. The headline uses the name fallback and a sensitivity row uses IDs only (`name_fallback=False`).

## Evidence and gaps

The original bullets below describe the 2026-11-08 implementation snapshot. As of
2026-11-24, the parser is integrated and has seen the eight-answer real Qwen pilot;
saved item counts were reproduced. The full 96-answer development review above
remains to be run. Keep the first development configuration fixed during that run;
any later development-only change must be separately versioned and compared before
the final evaluation freeze.

- Tests: `tests/test_attribute_parse.py`, `tests/test_answer_items.py`, `tests/test_resolve.py` (32 passing on 2026-11-08).
  All use synthetic strings and a synthetic ATT&CK bundle.
- Not yet done: the parser has not seen real Qwen2.5-7B output, the resolver has not run on the real bundle at
  8543c5b, and neither is called from `eval/run.py` or from the RAG and unguided pipelines.
- Freeze: the parser decides what counts as an answer. Freeze it, with the prompt's output format, before the first
  development run, and do not change it after results are seen (as D18 does for the keyword baseline).
- Check on first real output: run the parser on a sample of generations from each arm and read the items it returns
  against the raw text. Count the answers that yield no items. A high rate means the prompt format needs work, not the
  scorer.
