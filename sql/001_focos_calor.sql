-- 001_focos_calor.sql
-- Cria a tabela de focos de calor. Rodar uma vez no Editor SQL do Supabase.

create extension if not exists vector;   -- usaremos no RAG

create table if not exists public.focos_calor (
  id bigint generated always as identity primary key,
  latitude double precision not null,
  longitude double precision not null,
  acq_date date not null,
  acq_time text not null,            -- HHMM em UTC
  satellite text not null,
  confidence text,
  frp double precision,
  adquirido_em timestamptz,
  unique (latitude, longitude, acq_date, acq_time, satellite)
);

-- Segurança: bloqueia acesso público; só a chave de servidor acessa
alter table public.focos_calor enable row level security;

-- Permissões para a chave de servidor (service_role) usada pelo script Python
grant select, insert, update
on table public.focos_calor
to service_role;