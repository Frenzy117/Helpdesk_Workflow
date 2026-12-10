'''Retrieval layer for the policy agent: one search() function with interchangeable backends.

Backends (choose with the RETRIEVAL_BACKEND environment variable):
  keyword     substring matching over the configured chunks file (the baseline to beat)
  local       sentence-transformers embeddings + NumPy cosine similarity, cached on disk
  databricks  a Databricks Delta Sync index queried through the Python client
'''

import hashlib
import json
import os
from pathlib import Path

import numpy as np

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def _configured_data_path(name):
    path = Path(os.environ[name])
    return path if path.is_absolute() else Path(__file__).resolve().parent / path


CHUNKS_PATH = _configured_data_path('CHUNKS_PATH')
LOCAL_EMBEDDINGS_CACHE = _configured_data_path('LOCAL_EMBEDDINGS_CACHE')
DEFAULT_EXCLUDED = ('case_study', 'appendix')
RESULT_FIELDS = ['chunk_id','doc_id', 'section', 'section_type', 'has_placeholder', 'text']
STOP_WORDS = {
    'what', 'is', 'the', 'a', 'an', 'of', 'for', 'to', 'do', 'does', 'how', 'many', 'much', 'can',
    'i', 'my', 'we', 'are', 'and', 'or', 'in', 'on', 'at', 'about', 'our', 'company', 'me',
}

def load_chunks(path=None):
    with Path(path or CHUNKS_PATH).open(encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]

class KeywordBackend:
    '''Baseline: the share of query words that appear anywhere in a chunk.'''
    name = 'keyword'

    def __init__(self, chunks = None):
        self.chunks = chunks if chunks is not None else load_chunks()
        self.lowered = [c['text'].lower() for c in self.chunks]

    def search(self, query, n):
        words = {w.strip('.,?!:;()[]').lower() for w in query.split()} - STOP_WORDS
        words.discard('')
        scored = []
        for chunk, text in zip(self.chunks, self.lowered):
            score = sum(1 for w in words if w in text) / max(len(words),1)
            if score > 0:
                scored.append((chunk,score))
                scored.sort(key=lambda pair: -pair[1])
        return scored[:n]

def _unit(matrix):
    matrix = np.asarray(matrix, dtype= np.float32)
    norms = np.linalg.norm(matrix, axis = -1, keepdims=True)
    return matrix/ np.maximum(norms, 1e-9)

class LocalBackend:
    '''Embeds every chunk once, caches the vectors, and ranks by cosine similarity'''
    name = 'local'
    def __init__(self, chunks=None, embed_fn=None, model_tag=None, cache_path=None):
        self.chunks = chunks if chunks is not None else load_chunks()
        self.model_tag = model_tag or os.environ['LOCAL_EMBEDDING_MODEL']
        self.embed_fn = embed_fn or self._default_embed_fn(self.model_tag)
        self.cache_path = Path(cache_path) if cache_path is not None else LOCAL_EMBEDDINGS_CACHE
        self.matrix = self._load_or_build()

    @staticmethod
    def _default_embed_fn(model_name):
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(model_name)
        return lambda texts: model.encode(list(texts), show_progress_bar=False)

    def _digest(self):
        joined = chr(10).join(c['chunk_id'] + '|' + c['text'] for c in self.chunks)
        return hashlib.sha1((self.model_tag + '||' + joined).encode('utf-8')).hexdigest()

    def _load_or_build(self):
        digest = self._digest()
        if self.cache_path.exists():
            cached = np.load(self.cache_path, allow_pickle=False)
            if str(cached['digest'][0]) == digest:
                return cached['matrix']
        matrix = _unit(self.embed_fn([c['text'] for c in self.chunks]))
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(self.cache_path, digest=np.array([digest]), matrix=matrix)
        return matrix

    def search(self, query, n):
        q = _unit(self.embed_fn([query]))[0]
        scores = self.matrix @ q
        top = np.argsort(-scores)[:n]
        return [(self.chunks[i], float(scores[i])) for i in top]

class DatabricksBackend:
    '''Queries the Delta Sync Index created by embed.py'''
    name = 'databricks'

    def __init__(self, client=None):
        self.endpoint = os.environ['DATABRICKS_ENDPOINT']
        self.index_name = os.environ['DATABRICKS_INDEX']
        if client is None:
            try:
                from databricks.ai_search.client import AISearchClient as Client
            except ImportError:
                from databricks.vector_search.client import VectorSearchClient as Client
            client = Client(workspace_url=os.environ['DATABRICKS_HOST'],
                            personal_access_token=os.environ['DATABRICKS_TOKEN'],
                            disable_notice=True,)
        self.index = client.get_index(endpoint_name=self.endpoint, index_name=self.index_name)

    def search(self, query, n):
        res = self.index.similarity_search(query_text=query, columns=RESULT_FIELDS, num_results=n)
        pairs = []
        for row in res['result']['data_array']:
            pairs.append((dict(zip(RESULT_FIELDS, row[:-1])), float(row[-1])))
        return pairs

_FACTORIES = {'keyword': KeywordBackend, 'local': LocalBackend, 'databricks': DatabricksBackend}
_CACHE = {}

def get_backend(name=None):
    name = (name or os.environ['RETRIEVAL_BACKEND']).lower()
    if name not in _FACTORIES:
        raise ValueError('Unknown backend ' + name + '. Choose from ' + ','.join(_FACTORIES))
    if name not in _CACHE:
        _CACHE[name] = _FACTORIES[name]()
    return _CACHE[name]

def search(query, k=5, exclude_types = DEFAULT_EXCLUDED, backend=None):
    '''Return up to k results, best first. Each is a dict of the chunk fields plus a score. 
    
    Results of the excluded section types are dropped after retrieval. The backend is asked for extra results first, so that filtering still leaves k.
    '''
    engine = get_backend(backend)
    raw = engine.search(query, max(k*4,20) if exclude_types else k)
    results = []
    for chunk, score in raw:
        if chunk.get('section_type') in exclude_types:
            continue
        item = {field: chunk.get(field) for field in RESULT_FIELDS}
        item['score'] = round(score, 4)
        results.append(item)
        if len(results) == k:
            break
    return results
    

