"""
Document ingestion pipeline: PDF → extract → chunk → save as JSON index
"""
import json
import logging
import re
import sys
import unicodedata
from pathlib import Path

logging.getLogger("pdfminer").setLevel(logging.ERROR)

from pdfminer.high_level import extract_text

DOCS_DIR = Path(__file__).parent.parent / "docs"
INDEX_DIR = Path(__file__).parent.parent / "index"
CHUNKS_FILE = INDEX_DIR / "chunks.json"

CHUNK_SIZE = 350
CHUNK_OVERLAP = 70


def extract_pdf(path: Path) -> str:
    raw = extract_text(str(path))
    return unicodedata.normalize("NFKC", raw)


def chunk_text(text: str, doc_id: str, source: str) -> list[dict]:
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)

    chunks = []
    start = 0
    idx = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            nl = text.find('\n', end - 20, end + 60)
            if nl != -1:
                end = nl

        chunk = text[start:end].strip()
        if len(chunk) > 20:
            chunks.append({
                "id": f"{doc_id}_chunk{idx:03d}",
                "doc_id": doc_id,
                "source": source,
                "text": chunk,
                "char_start": start,
            })
            idx += 1

        if end == len(text):
            break
        start = end - CHUNK_OVERLAP

    return chunks


def ingest_all() -> list[dict]:
    INDEX_DIR.mkdir(exist_ok=True)
    all_chunks: list[dict] = []

    pdf_files = sorted(DOCS_DIR.glob("*.pdf"))
    if not pdf_files:
        print("No PDFs found in", DOCS_DIR)
        sys.exit(1)

    for pdf_path in pdf_files:
        if "(1)" in pdf_path.name:
            continue

        doc_id = pdf_path.stem.replace(" ", "_")
        print(f"[ingest] {pdf_path.name}")

        try:
            text = extract_pdf(pdf_path)
        except Exception as e:
            print(f"  ERROR: {e}")
            continue

        chunks = chunk_text(text, doc_id, pdf_path.name)
        print(f"  → {len(text):,} chars → {len(chunks)} chunks")
        all_chunks.extend(chunks)

    with open(CHUNKS_FILE, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)

    print(f"\n[ingest] Total {len(all_chunks)} chunks → {CHUNKS_FILE}")
    return all_chunks


if __name__ == "__main__":
    ingest_all()
