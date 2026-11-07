# Field-retention variant and E7/E8 search protocol

Declared before execution. Local development-only exploration, not adopted policy or Kaggle
results. Keep baseline formatter/indexes intact; no test capture/gold access or time corrections.

## Storage / secondary variant

Preflight: about 31 GiB free, seven baseline indexes about 1.8 GiB. Require twice measured
baseline bytes plus 8 GiB free before starting; stop copying below 8 GiB. Copy only verified
single-dev-capture folders into a new variant root. No original database is opened for writes.

Experimental formatter appends only nonempty ServiceFileName and ImagePath, generically across
all seven dev captures, to unchanged retained event text. It is NOT a default allowlist change.
Copy unchanged vectors; replace all old parts for each changed event with newly split/embedded
parts (pinned MiniLM, 256-token guard, 128-token repeated context). Remove stale copied
provenance entries, add exact new spans, reconcile IDs/counts and round-trip changed text/metadata.
Preserve baseline manifests/checkpoints. Independent variant manifests identify policy, script,
sources and origin; the old copied historical smoke files are not variant acceptance results.
A variant with unchanged text reuses all vectors. ANN graph updates are a possible confound;
future retrieval comparisons need explicit controls, not a claim that every difference is
caused purely by added evidence. Building the variant is not a measured retrieval win.

## E7 — parent-event keyword representation

Use all 48 frozen questions and the UNCHANGED seven baseline indexes. Build auxiliary BM25
over one original retained formatted text per event, not repeated chunk prefixes. Same analyzer,
k1=1.2/b=.75. Top 50 parents: order each parent's stored parts by descending count of distinct
query-token overlaps with original body text, opaque ID tie-break. Round-robin across parent
ranked groups until 50 unique parts. No reference terms, labels, hand-written synonyms or field
boosts. Compare parent-keyword-only and parent-keyword/vector equal RRF(60) vs old dense and
chunk-BM25/RRF controls. The two omitted fields remain excluded in this search experiment.

## E8 — host/source diversification

Same pinned CPU query embedding, unchanged vectors. Enumerate exact canonical host and log_source
metadata values from the current capture only; no short/FQDN alias merging, PID or time joins.
For each bucket fetch up to 10 results with an AND capture/bucket filter. Protect the five
saved dense seeds, then round-robin bucket lists in stable value order, deduplicate, append
dense tail and cap at 50. Single-value dimensions fall back to dense unchanged. Test host,
source and combined host+source arms separately on EVERY dev query, not just favorable queries.
Combined arm orders host buckets then source buckets; this exploratory priority can backfire.
No dynamic parameter adjustment after seeing results. Extra filtered-search cost must be logged.

## Shared comparison / limits

Keep all five E6 arms as controls; ten arms × 48 questions × three caps = 1,440 contexts.
Same whole-chunk packer and 1,024/2,048/4,096 MiniLM proxy-token caps (not Qwen limits).
Same 27 diagnostic reference events / 39 source fields (37 retained, two omitted), loaded
after selectors finish within each capture. Record per-query identities gained/lost/mixed,
partial/complete fields, context IDs/tokens, build/query/packing time. Compare E7 with prior
hybrid as well as dense; compare E8 with dense. Verify all 720 E6 contexts/IDs/tokens reproduce.
References are non-exhaustive, capture-wide and not per-query necessity gold. Repeated dev
tuning is not independent validation. No automatic adoption, accuracy or universal-gain claim.
No Qwen/GPU execution. E7/E8 include CPU query embedding/filtered searches whereas saved dense
is replayed, so wall times are not fair end-to-end latency comparisons. Kaggle reproduction,
human relevance review and timestamp-basis agreement remain required.
