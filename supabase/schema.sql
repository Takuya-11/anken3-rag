-- Run this in Supabase SQL Editor (once)

-- Enable pgvector extension
create extension if not exists vector;

-- Document chunks table
create table if not exists document_chunks (
  id          text primary key,
  doc_id      text        not null,
  source      text        not null,
  text        text        not null,
  char_start  integer     default 0,
  embedding   vector(1024),           -- voyage-multilingual-2: 1024 dims
  created_at  timestamptz default now()
);

-- IVFFlat index for fast cosine similarity search
-- lists = sqrt(row count); adjust when total rows grow beyond 10,000
create index if not exists document_chunks_embedding_idx
  on document_chunks
  using ivfflat (embedding vector_cosine_ops)
  with (lists = 50);

-- Helper function: vector similarity search
create or replace function match_chunks(
  query_embedding  vector(1024),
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
    1 - (embedding <=> query_embedding) as similarity
  from document_chunks
  where 1 - (embedding <=> query_embedding) > match_threshold
  order by embedding <=> query_embedding
  limit match_count;
$$;
