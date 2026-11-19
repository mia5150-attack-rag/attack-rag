"""Role in the study: retrieval experiments E7 and E8. E7 ranks whole events by keyword before choosing their
parts; E8 spreads the retrieved chunks across hosts and log sources. Experimental: it produces no reported
number, and no method tested here was adopted (docs/RETRIEVAL_IMPROVEMENT_LOG.md).

Fixed E7 parent lexical and E8 metadata diversification; no reference inputs.
"""
from collections import Counter
from attack_rag.schemas import LogChunk
from attack_rag.ingest.chunk import chunk_cleaned_event
from attack_rag.retrieval.lexical import BM25Index, reciprocal_rank_fusion, tokenize
from attack_rag.retrieval.context_expansion import parent_event_id


def round_robin(groups, limit=50, protected=(), tail=()):
    if limit<1: raise ValueError('Positive limit required')
    ordered = []
    seen = {}
    capture = None
    def add(chunk):
        nonlocal capture
        chunk.validate()
        if capture is None: capture = chunk.capture_id
        if chunk.capture_id!=capture or chunk.metadata.get('capture_id')!=capture:
            raise ValueError('Cross-capture round robin')
        if chunk.chunk_id in seen and seen[chunk.chunk_id]!=chunk:
            raise ValueError('Conflicting duplicate chunk')
        if chunk.chunk_id not in seen:
            seen[chunk.chunk_id]=chunk
            ordered.append(chunk)
    for c in protected: add(c)
    for i in range(max((len(g) for g in groups),default=0)):
        for group in groups:
            if i<len(group): add(group[i])
            if len(ordered)>=limit: return ordered[:limit]
    for c in tail:
        add(c)
        if len(ordered)>=limit: break
    return ordered[:limit]


class ParentLexical:
    def __init__(self,records,chunks,provenance):
        self.index = BM25Index([chunk_cleaned_event(r) for r in records],k1=1.2,b=.75)
        self.groups = {}
        self.provenance = provenance
        for key,chunk in chunks.items():
            p = provenance[key]
            parent = parent_event_id(key)
            original = self.index.chunks[parent].text
            if chunk.text!=p['prefix']+original[p['start']:p['end']]:
                raise ValueError('Parent text/provenance mismatch')
            self.groups.setdefault(parent,[]).append(chunk)
    def query(self,text):
        query_terms = set(tokenize(text))
        parents = self.index.query(text,50)
        def score(chunk):
            p = self.provenance[chunk.chunk_id]
            body = self.index.chunks[parent_event_id(chunk.chunk_id)].text[p['start']:p['end']]
            return (-len(query_terms & set(tokenize(body))),chunk.chunk_id)
        groups = [sorted(self.groups[key],key=score) for key,_ in parents]
        return round_robin(groups,50)


def diversified_groups(collection,vector,capture,chunks,field):
    counts = Counter(c.metadata.get(field) for c in chunks.values() if c.metadata.get(field) is not None)
    if len(counts)<2: return []
    groups = []
    for value in sorted(counts,key=str):
        where = {'$and':[{'capture_id':capture},{field:value}]}
        result = collection.query(query_embeddings=[vector],n_results=min(10,counts[value]),where=where,
                                  include=['documents','metadatas','distances'])
        group = []
        for key,text,meta in zip(result['ids'][0],result['documents'][0],result['metadatas'][0]):
            chunk = chunks[key]
            if meta.get('capture_id')!=capture or meta.get(field)!=value or (text,meta)!=(chunk.text,dict(chunk.metadata)):
                raise ValueError('Filtered-search scope/evidence mismatch')
            group.append(chunk)
        groups.append(group)
    return groups


def extra_arms(text,dense,chunks,parent_index,collection,embedder):
    parent = parent_index.query(text)
    hybrid = [chunks[key] for key in reciprocal_rank_fusion([[c.chunk_id for c in dense],[c.chunk_id for c in parent]],50,60)]
    vector = embedder.embed([text])[0]
    capture = dense[0].capture_id
    hosts = diversified_groups(collection,vector,capture,chunks,'host')
    sources = diversified_groups(collection,vector,capture,chunks,'log_source')
    def select(groups):
        return round_robin(groups,50,dense[:5],dense[5:]) if groups else dense
    return [('parent_keyword',parent),('parent_hybrid_rrf',hybrid),('host_diverse',select(hosts)),
            ('source_diverse',select(sources)),('host_source_diverse',select(hosts+sources))]
