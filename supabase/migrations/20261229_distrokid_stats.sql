-- Unbound Frequency HQ 3.0 — private DistroKid earnings rows
-- Run once in the Supabase SQL Editor after the cover-art migration.
-- Staff can read. Owner and Editor can import. Only Owner can delete.
-- No anonymous access.

create table if not exists public.uf_distrokid_earnings (
  id uuid primary key default gen_random_uuid(),
  row_hash text not null unique,
  date_inserted date,
  reporting_date date,
  sale_month text not null default '',
  store text not null default '',
  artist text not null default '',
  title text not null default '',
  isrc text not null default '',
  upc text not null default '',
  quantity integer not null default 0,
  team_percentage numeric,
  source_type text not null default '',
  country text not null default '',
  songwriter_withheld numeric not null default 0,
  earnings_usd numeric not null default 0,
  recoup_usd numeric,
  imported_at timestamptz not null default now(),
  imported_by uuid default auth.uid()
);

create index if not exists uf_earnings_artist_idx on public.uf_distrokid_earnings(artist);
create index if not exists uf_earnings_month_idx on public.uf_distrokid_earnings(sale_month);
create index if not exists uf_earnings_store_idx on public.uf_distrokid_earnings(store);

revoke all on public.uf_distrokid_earnings from anon;
grant select, insert, delete on public.uf_distrokid_earnings to authenticated;

alter table public.uf_distrokid_earnings enable row level security;

drop policy if exists "uf earnings readable by staff" on public.uf_distrokid_earnings;
drop policy if exists "uf earnings insert editorial" on public.uf_distrokid_earnings;
drop policy if exists "uf earnings delete owner" on public.uf_distrokid_earnings;

create policy "uf earnings readable by staff"
  on public.uf_distrokid_earnings for select to authenticated
  using ((select uf_private.has_role(array['owner','editor','reviewer'])));

create policy "uf earnings insert editorial"
  on public.uf_distrokid_earnings for insert to authenticated
  with check ((select uf_private.has_role(array['owner','editor'])));

create policy "uf earnings delete owner"
  on public.uf_distrokid_earnings for delete to authenticated
  using ((select uf_private.has_role(array['owner'])));
