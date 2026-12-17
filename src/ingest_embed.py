"""
Production ingestion pipeline: PDF → chunk → embed (Voyage AI) → upsert (Supabase pgvector)

Usage:
    PYTHONPATH=src python3 src/ingest_embed.py
"""
import os
import sys
from pathlib import Path

import voyageai
from dotenv import load_dotenv
from supabase import create_client

from ingest import ingest_all

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

EMBED_MODEL = "voyage-multilingual-2"
EMBED_BATCH = 32   # Voyage AI max: 128; keep lower for stability
TABLE = "document_chunks"


def _require_env(*keys: str) -> None:
    missing = [k for k in keys if not os.environ.get(k)]
    if missing:
        print(f"ERROR: missing env vars: {', '.join(missing)}")
        print("  → Set them in .env (see .env.example)")
        sys.exit(1)


def embed_chunks(chunks: list[dict]) -> list[dict]:
    vc = voyageai.Client(api_key=os.environ["VOYAGE_API_KEY"])

    texts = [c["text"] for c in chunks]
    total = len(texts)
    all_embeddings: list[list[float]] = []

    for i in range(0, total, EMBED_BATCH):
        batch = texts[i : i + EMBED_BATCH]
        result = vc.embed(batch, model=EMBED_MODEL, input_type="document")
        all_embeddings.extend(result.embeddings)
        print(f"  embedded {min(i + EMBED_BATCH, total)}/{total} chunks")

    for chunk, emb in zip(chunks, all_embeddings):
        chunk["embedding"] = emb

    return chunks


def upsert_chunks(chunks: list[dict]) -> None:
    sb = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SERVICE_ROLE_KEY"],
    )

    rows = [
        {
            "id": c["id"],
            "doc_id": c["doc_id"],
            "source": c["source"],
            "text": c["text"],
            "char_start": c.get("char_start", 0),
            "embedding": c["embedding"],
        }
        for c in chunks
    ]

    batch_size = 100
    for i in range(0, len(rows), batch_size):
        batch = rows[i : i + batch_size]
        sb.table(TABLE).upsert(batch).execute()
        print(f"  upserted {min(i + batch_size, len(rows))}/{len(rows)} rows")


def main() -> None:
    _require_env("VOYAGE_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")

    print("=" * 60)
    print(" Ingestion Pipeline")
    print("=" * 60)

    print("\n[1/3] PDF → chunks")
    chunks = ingest_all()
    print(f"      {len(chunks)} chunks ready")

    print(f"\n[2/3] Embedding with {EMBED_MODEL}")
    chunks = embed_chunks(chunks)
    print(f"      {len(chunks)} embeddings generated")

    print(f"\n[3/3] Upsert to Supabase pgvector → {TABLE}")
    upsert_chunks(chunks)

    print("\n" + "=" * 60)
    print(f" Done. {len(chunks)} chunks stored in Supabase.")
    print("=" * 60)


if __name__ == "__main__":
    main()
