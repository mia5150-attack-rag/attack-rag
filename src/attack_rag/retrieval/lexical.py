"""Keyword search over log chunks, and merging of ranked lists. Experimental: not used by the reported systems.

Where it fits. The RAG condition retrieves log chunks by vector similarity (dense retrieval, D38). This
module was written to test an alternative on the development captures: rank the chunks of a capture by
the words they share with the query (BM25), then merge that ranking with the vector ranking (reciprocal
rank fusion). The experiment is E4 in docs/RETRIEVAL_IMPROVEMENT_LOG.md. It was not adopted.

Not to be confused with the keyword baseline (baseline/keyword.py, D18). The baseline matches a whole
capture against ATT&CK technique descriptions and involves no model. This module ranks the chunks of one
capture against the query text, as a retrieval step in front of the model.

It works on chunk text that already exists and reads no labels.
Terms are defined in docs/GLOSSARY.md.
"""
from collections import Counter, defaultdict
import math
import re
from collections.abc import Sequence
from ..schemas import LogChunk


def tokenize(text: str) -> list[str]:
    """Split text into lower-case runs of letters and digits."""
    # Deliberately plain and fixed: no synonyms, no stemming, no stop-word list, no vocabulary taken from
    # the labels and no extra weight for any term. Nothing here can be tuned toward the answers.
    return re.findall(r"[a-z0-9]+", text.casefold())


class BM25Index:
    """BM25 keyword index over the chunks of one capture.

    BM25 scores a chunk for a query by adding up, over the query's words, a weight that grows with how
    often the word occurs in the chunk (with diminishing returns), shrinks for long chunks, and is larger
    for words that few chunks contain.

    k1 sets how quickly repeated occurrences stop adding to the score. b sets how strongly long chunks
    are penalised (0 means no penalty, 1 the full penalty). The defaults, 1.2 and 0.75, are the fixed
    settings declared for the experiment (docs/E6_ALL_DEV_COMPARISON.md).
    """
    def __init__(self, chunks: Sequence[LogChunk], k1=1.2, b=0.75):
        # Refuse settings outside the meaningful range.
        if not math.isfinite(k1) or k1<=0 or not 0<=b<=1:
            raise ValueError("Invalid BM25 constants")
        self.k1,self.b=k1,b
        # Three lookup tables:
        #   chunks:   chunk ID -> the chunk
        #   lengths:  chunk ID -> its length in words
        #   postings: word -> the chunks that contain it, each with the number of occurrences
        self.chunks={}
        self.lengths={}
        self.postings=defaultdict(list)
        # Every chunk must belong to the capture of the first one. A search never crosses captures.
        capture=chunks[0].capture_id if chunks else None
        for chunk in chunks:
            # Leakage guard: a chunk's index metadata may hold only the allowed keys (D4).
            chunk.validate()
            if chunk.capture_id!=capture or chunk.metadata.get('capture_id')!=capture:
                raise ValueError('BM25 index must be capture-scoped')
            if chunk.chunk_id in self.chunks:
                raise ValueError('Duplicate chunk ID')
            self.chunks[chunk.chunk_id]=chunk
            # Count the words of this chunk and file them in the tables.
            terms=Counter(tokenize(chunk.text))
            self.lengths[chunk.chunk_id]=sum(terms.values())
            for term,frequency in terms.items():
                self.postings[term].append((chunk.chunk_id,frequency))
        # Average chunk length in words, used to normalise for length.
        self.average_length=sum(self.lengths.values())/len(chunks) if chunks else 0

    def query(self, text: str, top_k=50) -> list[tuple[str,float]]:
        """Rank the chunks for a query text.

        Returns up to top_k pairs of (chunk ID, score), best first. Equal scores are ordered by chunk ID,
        so the ranking is deterministic."""
        if top_k<1 or not text.strip():
            raise ValueError('Positive top_k and nonempty query required')
        # An empty index has nothing to return.
        if not self.average_length:
            return []
        scores=defaultdict(float)
        # n: the number of chunks in this capture's index.
        n=len(self.chunks)
        # Each distinct word of the query counts once. Sorted order keeps the arithmetic reproducible.
        for term in sorted(set(tokenize(text))):
            posting=self.postings.get(term,())
            if not posting:
                continue
            # Rarity of the word (inverse document frequency): larger when fewer chunks contain it.
            idf=math.log(1+(n-len(posting)+0.5)/(len(posting)+0.5))
            for key,tf in posting:
                # Length normalisation: a chunk longer than average needs more occurrences for the same score.
                norm=self.k1*(1-self.b+self.b*self.lengths[key]/self.average_length)
                # The BM25 score of this word in this chunk, added to the chunk's total.
                scores[key]+=idf*tf*(self.k1+1)/(tf+norm)
        return sorted(scores.items(),key=lambda item:(-item[1],item[0]))[:top_k]


def reciprocal_rank_fusion(rankings, top_k=50, constant=60):
    """Merge several rankings of chunk IDs into one (reciprocal rank fusion).

    A chunk at rank r in one ranking receives 1 / (constant + r) from it, and the contributions are added
    up. Chunks that rank high in several lists come first. Only ranks are used, so the scores of the
    keyword search and the vector search do not have to be on the same scale.

    The experiment used equal weights, constant 60, the top 50 of each list and a final list of 50
    (docs/E6_ALL_DEV_COMPARISON.md). Returns up to top_k chunk IDs, best first, ties ordered by ID.
    """
    if top_k<1 or constant<=0:
        raise ValueError('Positive fusion constants required')
    scores=defaultdict(float)
    for ranking in rankings:
        # Drop repeated IDs within one ranking, keeping the first occurrence. A chunk then votes once per
        # ranking, and repeats do not push later chunks down.
        unique=list(dict.fromkeys(ranking))
        for rank,key in enumerate(unique,1):
            scores[key]+=1/(constant+rank)
    return sorted(scores,key=lambda key:(-scores[key],key))[:top_k]
