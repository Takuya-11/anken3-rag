"""
BM25-based search with bigram tokenization for Japanese text
"""
import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

CHUNKS_FILE = Path(__file__).parent.parent / "index" / "chunks.json"


def tokenize(text: str) -> list[str]:
    """Unigrams + bigrams for Japanese; word tokens for ASCII."""
    # Split on punctuation / spaces first
    words = re.findall(r'[^\s　、。！？「」『』（）【】…・\n]+', text)
    tokens = list(words)
    # Add character bigrams for Japanese coverage
    for w in words:
        tokens += [w[i:i+2] for i in range(len(w) - 1)]
    return tokens


class BM25Searcher:
    def __init__(self):
        with open(CHUNKS_FILE, encoding="utf-8") as f:
            self.chunks = json.load(f)
        tokenized = [tokenize(c["text"]) for c in self.chunks]
        self.bm25 = BM25Okapi(tokenized)

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        q_tokens = tokenize(query)
        scores = self.bm25.get_scores(q_tokens)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [
            {**self.chunks[i], "score": float(scores[i])}
            for i in ranked[:top_k]
            if scores[i] > 0
        ]


_searcher: BM25Searcher | None = None


def get_searcher() -> BM25Searcher:
    global _searcher
    if _searcher is None:
        _searcher = BM25Searcher()
    return _searcher
