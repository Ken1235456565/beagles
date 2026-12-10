"""Frozen sources, BM25, local dense embeddings and reciprocal-rank fusion.

No downloads or outbound calls. Similarity is a ranking signal, never a clinical
confidence or proof that a quoted passage supports a conclusion.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Protocol, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def sha256(content: str | bytes) -> str:
    return hashlib.sha256(content.encode() if isinstance(content,str) else content).hexdigest()


class Source(BaseModel):
    model_config=ConfigDict(frozen=True,extra='forbid',strict=True)
    source_id: str=Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$')
    title: str=Field(min_length=1,max_length=1000)
    body: str=Field(min_length=1,max_length=200000)
    url: str=Field(pattern=r'^https://',max_length=2000)
    body_sha256: str=Field(pattern=r'^[0-9a-f]{64}$')
    source_family: str
    near_duplicate_group: str
    license: str
    license_url: str
    fetched_at: str
    authors: str | None=None
    doi: str | None=None
    published: str | None=None
    retrieval_url: str | None=None
    raw_record_sha256: str | None=None
    synthetic: bool=False

    def checked(self):
        if sha256(self.body)!=self.body_sha256:
            raise ValueError('Source body hash mismatch: '+self.source_id)
        return self


@dataclass(frozen=True)
class Passage:
    passage_id: str
    source_id: str
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float


def tokens(text: str) -> list[str]:
    return re.findall(r'[a-z0-9]+',text.lower())


class Encoder(Protocol):
    def encode(self,texts: list[str],*,query: bool=False): ...


class LocalBGE:
    """Pinned BAAI ONNX CLS pooling; CPU only, two threads, 512 tokens.

    The manifest checks every executable model/tokenizer byte before use.
    """
    def __init__(self,model_dir: str | Path,threads: int=2):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        if not 1<=threads<=4:raise ValueError('CPU thread budget must be 1..4')
        root=Path(model_dir); self.manifest=json.loads((root/'manifest.json').read_text())
        names={r['path'] for r in self.manifest['files']}
        if not {'onnx/model.onnx','tokenizer.json'}<=names:
            raise ValueError('Missing model/tokenizer receipt')
        for entry in self.manifest['files']:
            f=(root/entry['path']).resolve()
            if not f.is_relative_to(root.resolve()) or sha256(f.read_bytes())!=entry['sha256']:
                raise ValueError('Embedding asset hash mismatch')
        self.tokenizer=Tokenizer.from_file(str(root/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding()
        opt=ort.SessionOptions();opt.intra_op_num_threads=threads;opt.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(root/'onnx/model.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
        self.input_names={i.name for i in self.session.get_inputs()}

    def encode(self,texts: list[str],*,query: bool=False):
        import numpy as np
        arrays=[]
        for k in range(0,len(texts),16):
            batch=texts[k:k+16]
            if query:batch=['Represent this sentence for searching relevant passages: '+t for t in batch]
            enc=self.tokenizer.encode_batch(batch)
            values={'input_ids':np.array([e.ids for e in enc],dtype=np.int64),
                    'attention_mask':np.array([e.attention_mask for e in enc],dtype=np.int64),
                    'token_type_ids':np.array([e.type_ids for e in enc],dtype=np.int64)}
            result=self.session.run(None,{k:v for k,v in values.items() if k in self.input_names})[0]
            v=result[:,0,:] if result.ndim==3 else result
            norm=np.linalg.norm(v,axis=1,keepdims=True)
            if not np.all(np.isfinite(v)) or np.any(norm==0):raise ValueError('Invalid embedding output')
            arrays.append(v/norm)
        return np.concatenate(arrays) if arrays else np.empty((0,384),dtype=np.float32)


class Corpus:
    def __init__(self,sources: list[Source],chunk_chars: int=900,overlap_chars: int=150):
        if not 200<=chunk_chars<=1600 or not 0<=overlap_chars<chunk_chars:
            raise ValueError('Invalid chunk configuration')
        if not sources:raise ValueError('Corpus is empty')
        self.sources={s.source_id:s.checked() for s in sources}
        if len(self.sources)!=len(sources):raise ValueError('Duplicate source IDs')
        passages=[]
        for source in sources:
            start=0
            while start<len(source.body):
                end=min(start+chunk_chars,len(source.body))
                if end<len(source.body):
                    space=source.body.rfind(' ',start+chunk_chars//2,end)
                    if space>start:end=space
                passages.append(Passage(f'{source.source_id}:{start}-{end}',source.source_id,start,end,source.body[start:end]))
                if end==len(source.body):break
                start=end-overlap_chars
                while start<end and source.body[start-1:start]!=' ':start+=1
        self.passages=tuple(passages)
        self.by_id={p.passage_id:p for p in passages}
        self.fingerprint=sha256(json.dumps([s.model_dump() for s in sources],sort_keys=True))

    @classmethod
    def load(cls,path: str | Path,**kwargs):
        return cls([Source.model_validate_json(line) for line in Path(path).read_text().splitlines() if line.strip()],**kwargs)

    def verify(self,passage: Passage):
        source=self.sources[passage.source_id].checked()
        if self.by_id.get(passage.passage_id)!=passage or source.body[passage.start:passage.end]!=passage.text:
            raise ValueError('Passage no longer matches frozen source')
        return source


class Retriever:
    """Replaceable encoder, identical frozen passage set across all methods."""
    def __init__(self,corpus: Corpus,encoder: Encoder | None=None,k1: float=1.5,b: float=0.75,rrf_k: int=60):
        self.corpus=corpus;self.encoder=encoder;self.k1=k1;self.b=b;self.rrf_k=rrf_k
        docs=[tokens(corpus.sources[p.source_id].title+' '+p.text) for p in corpus.passages]
        self.counts=[Counter(d) for d in docs];self.lengths=[len(d) for d in docs]
        self.avg=sum(self.lengths)/len(docs)
        self.df=Counter(t for d in self.counts for t in d)
        self.vectors=None
        if encoder:self.vectors=encoder.encode([corpus.sources[p.source_id].title+' '+p.text for p in corpus.passages])

    def search(self,query: str,method: Literal['bm25','dense','hybrid']='bm25',top_k: int=5) -> list[Hit]:
        if method not in {'bm25','dense','hybrid'}:raise ValueError('Unknown retrieval method')
        if not isinstance(top_k,int) or isinstance(top_k,bool) or not 1<=top_k<=10:raise ValueError('top_k must be 1..10')
        query=query.strip()
        if not query or len(query)>1000 or not tokens(query):return []
        sparse=[]; n=len(self.counts)
        if method in {'bm25','hybrid'}:
            for i,c in enumerate(self.counts):
                score=0.0
                for t in set(tokens(query)):
                    f=c[t]
                    if not f:continue
                    idf=math.log(1+(n-self.df[t]+.5)/(self.df[t]+.5))
                    score+=idf*f*(self.k1+1)/(f+self.k1*(1-self.b+self.b*self.lengths[i]/self.avg))
                if score>0:sparse.append((i,score))
            sparse.sort(key=lambda x:(-x[1],self.corpus.passages[x[0]].passage_id))
        dense=[]
        if method in {'dense','hybrid'}:
            if self.encoder is None:raise ValueError('Dense retrieval requires a locally verified embedding model')
            scores=self.vectors@self.encoder.encode([query],query=True)[0]
            dense=sorted(enumerate(map(float,scores)),key=lambda x:(-x[1],self.corpus.passages[x[0]].passage_id))
        if method=='hybrid':
            scores=Counter()
            for ranked in [sparse,dense]:
                for rank,(i,_) in enumerate(ranked,1):scores[i]+=1/(self.rrf_k+rank)
            ranked=sorted(scores.items(),key=lambda x:(-x[1],self.corpus.passages[x[0]].passage_id))
        else:ranked=sparse if method=='bm25' else dense
        return [Hit(self.corpus.passages[i],score) for i,score in ranked[:top_k]]
