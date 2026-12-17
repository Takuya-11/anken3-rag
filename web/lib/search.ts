import { createClient } from "@supabase/supabase-js";

const EMBED_MODEL = "voyage-multilingual-2";
const DEFAULT_TOP_K = 4;
const DEFAULT_THRESHOLD = 0.3;

export type Chunk = {
  id: string;
  doc_id: string;
  source: string;
  text: string;
  similarity: number;
};

type CachedChunk = {
  id: string;
  doc_id: string;
  source: string;
  text: string;
  emb: number[];
};

let cache: CachedChunk[] | null = null;

function supabase() {
  return createClient(
    process.env.SUPABASE_URL!,
    process.env.SUPABASE_SERVICE_ROLE_KEY!
  );
}

async function embedQuery(text: string): Promise<number[]> {
  const res = await fetch("https://api.voyageai.com/v1/embeddings", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${process.env.VOYAGE_API_KEY}`,
    },
    body: JSON.stringify({ input: [text], model: EMBED_MODEL, input_type: "query" }),
  });
  if (!res.ok) throw new Error(`Voyage API error: ${res.status} ${await res.text()}`);
  const data = await res.json();
  return data.data[0].embedding as number[];
}

async function loadChunks(): Promise<CachedChunk[]> {
  if (cache) return cache;
  const { data, error } = await supabase()
    .from("document_chunks")
    .select("id, doc_id, source, text, embedding");
  if (error) throw new Error(`Supabase error: ${error.message}`);
  cache = (data ?? []).map((r) => ({
    id: r.id,
    doc_id: r.doc_id,
    source: r.source,
    text: r.text,
    emb: JSON.parse(r.embedding) as number[],
  }));
  return cache;
}

function cosineSim(a: number[], b: number[]): number {
  let dot = 0, na = 0, nb = 0;
  for (let i = 0; i < a.length; i++) {
    dot += a[i] * b[i];
    na += a[i] * a[i];
    nb += b[i] * b[i];
  }
  return dot / (Math.sqrt(na) * Math.sqrt(nb) + 1e-9);
}

export async function search(
  query: string,
  topK = DEFAULT_TOP_K,
  threshold = DEFAULT_THRESHOLD
): Promise<Chunk[]> {
  const [qEmb, chunks] = await Promise.all([embedQuery(query), loadChunks()]);
  return chunks
    .map((c) => ({ ...c, emb: undefined, similarity: cosineSim(qEmb, c.emb) }))
    .filter((c) => c.similarity >= threshold)
    .sort((a, b) => b.similarity - a.similarity)
    .slice(0, topK)
    .map(({ emb: _emb, ...rest }) => rest as Chunk);
}
