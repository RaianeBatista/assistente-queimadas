-- Armazena trechos dos PDFs e seus embeddings para busca semântica.
-- embeddinggemma gera vetores de 768 dimensões.

create extension if not exists vector;

create table if not exists public.document_chunks (
  id bigint generated always as identity primary key,
  source_file text not null,
  file_hash text not null,
  page_number integer not null check (page_number > 0),
  chunk_index integer not null check (chunk_index >= 0),
  content text not null,
  embedding vector(768) not null,
  created_at timestamptz not null default now(),
  unique (source_file, file_hash, page_number, chunk_index)
);

alter table public.document_chunks enable row level security;

grant select, insert, update, delete
on table public.document_chunks
to service_role;

grant usage, select
on sequence public.document_chunks_id_seq
to service_role;

create index if not exists document_chunks_embedding_idx
on public.document_chunks
using hnsw (embedding vector_cosine_ops);

create or replace function public.match_document_chunks(
  query_embedding vector(768),
  match_count integer default 5
)
returns table (
  id bigint,
  source_file text,
  page_number integer,
  chunk_index integer,
  content text,
  similarity double precision
)
language sql
stable
as $$
  select
    chunks.id,
    chunks.source_file,
    chunks.page_number,
    chunks.chunk_index,
    chunks.content,
    1 - (chunks.embedding <=> query_embedding) as similarity
  from public.document_chunks as chunks
  order by chunks.embedding <=> query_embedding
  limit least(greatest(match_count, 1), 50);
$$;

revoke all on function public.match_document_chunks(vector, integer)
from public, anon, authenticated;

grant execute on function public.match_document_chunks(vector, integer)
to service_role;
