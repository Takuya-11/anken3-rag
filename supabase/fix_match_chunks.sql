-- PostgREST は vector 型を直接受け取れないため float[] で受けて内部でキャスト
-- Supabase SQL Editor で実行してください

create or replace function match_chunks(
  query_embedding  float[],
  match_threshold  float    default 0.5,
  match_count      int      default 5
)
returns table (
  id         text,
  doc_id     text,
  source     text,
  text       text,
  similarity float
)
language sql stable
as $$
  select
    id, doc_id, source, text,
    1 - (embedding <=> query_embedding::vector) as similarity
  from document_chunks
  where 1 - (embedding <=> query_embedding::vector) > match_threshold
  order by embedding <=> query_embedding::vector
  limit match_count;
$$;
