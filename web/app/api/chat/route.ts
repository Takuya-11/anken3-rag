import Anthropic from "@anthropic-ai/sdk";
import { search, type Chunk } from "@/lib/search";

const client = new Anthropic();
const MODEL = "claude-haiku-4-5-20251001";

const SYSTEM_PROMPT = `あなたは社内文書検索AIです。
提供された「参照文書」の内容のみを根拠として、ユーザーの質問に日本語で簡潔に回答してください。

ルール:
1. 参照文書に記載がない情報は「文書には記載がありません」と明示する
2. 推測・補完・一般常識での回答はしない
3. 回答は箇条書きまたは短い文章で、要点のみ述べる`;

export async function POST(req: Request) {
  const { question } = await req.json();
  if (!question?.trim()) {
    return Response.json({ error: "質問を入力してください" }, { status: 400 });
  }

  let chunks: Chunk[] = [];
  try {
    chunks = await search(question);
  } catch (e) {
    return Response.json({ error: `検索エラー: ${e}` }, { status: 500 });
  }

  if (chunks.length === 0) {
    return Response.json({
      answer: "関連する文書が見つかりませんでした。",
      citations: [],
    });
  }

  const context = chunks
    .map((c, i) => `[文書${i + 1}: ${c.source}]\n${c.text}`)
    .join("\n\n---\n\n");

  const userMsg = `## 参照文書\n${context}\n\n## 質問\n${question}`;

  const stream = client.messages.stream({
    model: MODEL,
    max_tokens: 800,
    system: SYSTEM_PROMPT,
    messages: [{ role: "user", content: userMsg }],
  });

  const citations = [...new Set(chunks.map((c) => c.source))];

  const encoder = new TextEncoder();
  const readable = new ReadableStream({
    async start(controller) {
      for await (const event of stream) {
        if (
          event.type === "content_block_delta" &&
          event.delta.type === "text_delta"
        ) {
          controller.enqueue(
            encoder.encode(`data: ${JSON.stringify({ text: event.delta.text })}\n\n`)
          );
        }
      }
      controller.enqueue(
        encoder.encode(`data: ${JSON.stringify({ done: true, citations })}\n\n`)
      );
      controller.close();
    },
  });

  return new Response(readable, {
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache",
    },
  });
}
