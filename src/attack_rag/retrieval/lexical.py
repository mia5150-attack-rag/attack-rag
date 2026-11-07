"""Experimental BM25 and rank fusion on existing evidence text; not D18 classifier."""
from collections import Counter, defaultdict
import math
import re
from collections.abc import Sequence
from ..schemas import LogChunk


def tokenize(text: str) -> list[str]:
    # Fixed analyzer: no synonyms, stemming, stopwords, label vocabulary or boosts.
    return re.findall(r"[a-z0-9]+", text.casefold())


class BM25Index:
    def __init__(self, chunks: Sequence[LogChunk], k1=1.2, b=0.75):
        if not math.isfinite(k1) or k1<=0 or not 0<=b<=1:
            raise ValueError("Invalid BM25 constants")
        self.k1,self.b=k1,b
        self.chunks={}
        self.lengths={}
        self.postings=defaultdict(list)
        capture=chunks[0].capture_id if chunks else None
        for chunk in chunks:
            chunk.validate()
            if chunk.capture_id!=capture or chunk.metadata.get('capture_id')!=capture:
                raise ValueError('BM25 index must be capture-scoped')
            if chunk.chunk_id in self.chunks:
                raise ValueError('Duplicate chunk ID')
            self.chunks[chunk.chunk_id]=chunk
            terms=Counter(tokenize(chunk.text))
            self.lengths[chunk.chunk_id]=sum(terms.values())
            for term,frequency in terms.items():
                self.postings[term].append((chunk.chunk_id,frequency))
        self.average_length=sum(self.lengths.values())/len(chunks) if chunks else 0

    def query(self, text: str, top_k=50) -> list[tuple[str,float]]:
        if top_k<1 or not text.strip():
            raise ValueError('Positive top_k and nonempty query required')
        if not self.average_length:
            return []
        scores=defaultdict(float)
        n=len(self.chunks)
        for term in sorted(set(tokenize(text))):
            posting=self.postings.get(term,())
            if not posting:
                continue
            idf=math.log(1+(n-len(posting)+0.5)/(len(posting)+0.5))
            for key,tf in posting:
                norm=self.k1*(1-self.b+self.b*self.lengths[key]/self.average_length)
                scores[key]+=idf*tf*(self.k1+1)/(tf+norm)
        return sorted(scores.items(),key=lambda item:(-item[1],item[0]))[:top_k]


def reciprocal_rank_fusion(rankings, top_k=50, constant=60):
    if top_k<1 or constant<=0:
        raise ValueError('Positive fusion constants required')
    scores=defaultdict(float)
    for ranking in rankings:
        # Duplicates cannot cast extra votes or push later ranks downward.
        unique=list(dict.fromkeys(ranking))
        for rank,key in enumerate(unique,1):
            scores[key]+=1/(constant+rank)
    return sorted(scores,key=lambda key:(-scores[key],key))[:top_k]
