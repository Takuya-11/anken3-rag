-- ==========================================
-- documents テーブル + ベクトル類似検索
-- Supabase SQL Editor で実行してください
-- ==========================================

-- pgvector 拡張（未導入の場合）
create extension if not exists vector;

-- documents テーブル
create table if not exists documents (
  id          bigint primary key generated always as identity,
  title       text        not null,
  source      text        not null,              -- ファイル名 or URL
  content     text        not null,              -- チャンクテキスト
  chunk_index integer     not null default 0,    -- 文書内の何番目のチャンクか
  metadata    jsonb       not null default '{}', -- 拡張用（部署・タグなど）
  embedding   vector(1024),                      -- voyage-multilingual-2: 1024次元
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

-- 更新日時の自動更新
create or replace function update_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create or replace trigger documents_updated_at
  before update on documents
  for each row execute function update_updated_at();

-- IVFFlat インデックス（コサイン距離）
-- ※ データ投入後に再作成すると精度が上がる（lists = sqrt(行数) が目安）
create index if not exists documents_embedding_idx
  on documents
  using ivfflat (embedding vector_cosine_ops)
  with (lists = 50);

-- source / metadata 検索用インデックス
create index if not exists documents_source_idx on documents (source);
create index if not exists documents_metadata_idx on documents using gin (metadata);

-- ==========================================
-- ベクトル類似検索関数（float[] で受け取ってキャスト）
-- PostgREST は vector 型を直接受け取れないため
-- ==========================================
create or replace function match_documents(
  query_embedding  float[],
  match_threshold  float   default 0.4,
  match_count      int     default 5,
  filter_metadata  jsonb   default '{}'
)
returns table (
  id         bigint,
  title      text,
  source     text,
  content    text,
  chunk_index integer,
  metadata   jsonb,
  similarity float
)
language sql stable
as $$
  select
    id, title, source, content, chunk_index, metadata,
    1 - (embedding <=> query_embedding::vector) as similarity
  from documents
  where
    1 - (embedding <=> query_embedding::vector) > match_threshold
    and (filter_metadata = '{}' or metadata @> filter_metadata)
  order by embedding <=> query_embedding::vector
  limit match_count;
$$;
