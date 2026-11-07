# E4 protocol — fixed before examining results, 2026-11-07

Exploratory dev test motivated by E3, not an independent confirmation. No default adoption.
Scope: the three reviewed dev captures, 18 frozen main queries; no incident queries here.
All seven dev captures and held-out RAG evaluation remain later work.

- Corpus: unchanged stored chunk text, capture-scoped. No labels, paths/provenance or metadata
  values added to lexical text. Preserve repeated prefixes for this first single-factor test.
- Dense arm: replay existing top-50 vector rankings; verify every saved hit against its index.
- Lexical diagnostic arm: BM25, k1=1.2, b=0.75, positive IDF log(1+(N-df+0.5)/(df+0.5)).
  Analyzer: casefold then ASCII alphanumeric tokens, unique query terms, no stopwords,
  synonyms, stemming, technique vocabulary, identifier conversion or field boosts.
- Hybrid: equal-weight reciprocal-rank fusion of dense top-50 and BM25 top-50, constant=60;
  final top-50, stable chunk-ID ties. At most 100 branch candidates, not more final candidates.
- Same context packer and 1,024/2,048/4,096 MiniLM-tokenizer proxy maximums. No sibling/related
  expansion in any arm. The two retrieval branches are extra work, not compute-matched.
- Use unchanged query text. No source-inspection terms are injected into selection. Evaluator
  command references/provenance are loaded only after all candidate/context choices are fixed.
  Select pilot command references using the same evaluator audit approach as E3; source-term
  criteria and raw details stay private. These are non-exhaustive, not per-query answer keys.
- Report top-50 event/command coverage AND budget-limited context coverage per query, capture,
  use and budget. Record gained/lost reference identities, complete commands and displaced
  chunks, including mixed cases. Aggregate means cannot override regressions.
- Reproduce dense controls; run tests for BM25 formula, scoping, deterministic ties/fusion.
  Log commit/dirty status, input/settings/code hashes and failures. Do not use cached ranking
  replay duration as full retrieval latency. No re-embedding, Qwen or GPU needed.
- No parameter changes after viewing this run. Record negative outcomes. Before adoption,
  require wider reviewed dev evidence, real Qwen-tokenizer/budget checks and Kaggle reference
  execution. No held-out tuning and no universal-improvement claim.

Algorithm references (not claims of project benefit): [Lucene BM25 constants/IDF](https://lucene.apache.org/core/9_12_1/core/org/apache/lucene/search/similarities/BM25Similarity.html),
[Cormack et al., RRF, SIGIR 2009](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf).
This retriever is separate from the project's D18 keyword technique-classification baseline.
