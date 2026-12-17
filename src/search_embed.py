"""
Vector search: query → Voyage AI embedding → cosine similarity (Python/numpy) → top-k
Supabase から全チャンクをメモリにキャッシュし、RPC に依存しない方式。
"""
import json
import os
import numpy as np
from pathlib import Path

import voyageai
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

EMBED_MODEL = "voyage-multilingual-2"
DEFAULT_TOP_K = 4
DEFAULT_THRESHOLD = 0.4
TABLE = "document_chunks"

_vo: voyageai.Client | None = None
_sb: Client | None = None
_cache: list[dict] | None = None


def _voyage() -> voyageai.Client:
    global _vo
    if _vo is None:
        _vo = voyageai.Client(api_key=os.environ["VOYAGE_API_KEY"])
    return _vo


def _supabase() -> Client:
    global _sb
    if _sb is None:
        _sb = create_client(
            os.environ["SUPABASE_URL"],
            os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        )
    return _sb


def _load_chunks() -> list[dict]:
    global _cache
    if _cache is None:
        rows = _supabase().table(TABLE).select("id, doc_id, source, text, embedding").execute()
        _cache = []
        for r in rows.data:
            emb = np.array(json.loads(r["embedding"]), dtype=np.float32)
            _cache.append({**{k: v for k, v in r.items() if k != "embedding"}, "emb": emb})
        print(f"[search] loaded {len(_cache)} chunks from Supabase")
    return _cache


def search(query: str, top_k: int = DEFAULT_TOP_K, threshold: float = DEFAULT_THRESHOLD) -> list[dict]:
    q_emb = np.array(
        _voyage().embed([query], model=EMBED_MODEL, input_type="query").embeddings[0],
        dtype=np.float32,
    )

    chunks = _load_chunks()
    norms = np.linalg.norm(q_emb) * np.array([np.linalg.norm(c["emb"]) for c in chunks])
    sims = np.array([float(np.dot(q_emb, c["emb"])) for c in chunks]) / (norms + 1e-9)

    results = [
        {**{k: v for k, v in c.items() if k != "emb"}, "similarity": float(sims[i])}
        for i, c in enumerate(chunks)
        if sims[i] >= threshold
    ]
    results.sort(key=lambda x: x["similarity"], reverse=True)
    return results[:top_k]
