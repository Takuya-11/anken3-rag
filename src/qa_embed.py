"""
RAG Q&A: vector retrieval (pgvector) → Claude Haiku answer generation with citations

Usage:
    PYTHONPATH=src python3 src/qa_embed.py '有給休暇は何日もらえますか？'
"""
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from search_embed import search

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

MODEL = "claude-haiku-4-5-20251001"
TOP_K = 4

SYSTEM_PROMPT = """あなたは社内文書検索AIです。
提供された「参照文書」の内容のみを根拠として、ユーザーの質問に日本語で簡潔に回答してください。

ルール:
1. 参照文書に記載がない情報は「文書には記載がありません」と明示する
2. 推測・補完・一般常識での回答はしない
3. 回答は箇条書きまたは短い文章で、要点のみ述べる"""

CITATION_FOOTER = """
---
参照文書:
{lines}"""


def ask(question: str, top_k: int = TOP_K) -> dict:
    chunks = search(question, top_k=top_k)

    if not chunks:
        return {
            "answer": "関連する文書が見つかりませんでした。",
            "citations": [],
            "chunks": [],
        }

    context_parts = []
    for i, c in enumerate(chunks, 1):
        context_parts.append(f"[文書{i}: {c['source']}]\n{c['text']}")
    context = "\n\n---\n\n".join(context_parts)

    user_msg = f"""## 参照文書
{context}

## 質問
{question}"""

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model=MODEL,
        max_tokens=800,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )

    answer_text = response.content[0].text

    seen = set()
    citations = []
    for c in chunks:
        if c["source"] not in seen:
            seen.add(c["source"])
            citations.append(c["source"])

    return {"answer": answer_text, "citations": citations, "chunks": chunks}


def format_response(result: dict) -> str:
    citation_lines = "\n".join(f"{i+1}. {c}" for i, c in enumerate(result["citations"]))
    footer = CITATION_FOOTER.format(lines=citation_lines) if result["citations"] else ""
    return result["answer"] + footer


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python qa_embed.py '質問'")
        sys.exit(1)
    q = " ".join(sys.argv[1:])
    print(f"Q: {q}\n")
    result = ask(q)
    print(format_response(result))
