-- Unbound Frequency HQ — release cover art
-- Run this once in the Supabase SQL Editor of the existing private project.
-- Safe to re-run: columns, buckets and policies use IF NOT EXISTS / DROP IF EXISTS.
-- Does not grant anonymous access. Staff RLS remains authoritative.

alter table public.uf_managed_releases
  add column if not exists cover_path text;

comment on column public.uf_managed_releases.cover_path is
  'Private storage object path in bucket uf-private-covers. Null means fall back to artist artwork.';

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'uf-private-covers',
  'uf-private-covers',
  false,
  12582912,
  array['image/jpeg', 'image/png']
)
on conflict (id) do update
set public = false,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "uf covers readable by staff" on storage.objects;
drop policy if exists "uf covers insert editorial" on storage.objects;
drop policy if exists "uf covers update editorial" on storage.objects;
drop policy if exists "uf covers delete owner" on storage.objects;

create policy "uf covers readable by staff"
on storage.objects for select to authenticated
using (
  bucket_id = 'uf-private-covers'
  and (select uf_private.has_role(array['owner','editor','reviewer']))
);

create policy "uf covers insert editorial"
on storage.objects for insert to authenticated
with check (
  bucket_id = 'uf-private-covers'
  and (select uf_private.has_role(array['owner','editor']))
);

create policy "uf covers update editorial"
on storage.objects for update to authenticated
using (
  bucket_id = 'uf-private-covers'
  and (select uf_private.has_role(array['owner','editor']))
)
with check (
  bucket_id = 'uf-private-covers'
  and (select uf_private.has_role(array['owner','editor']))
);

create policy "uf covers delete owner"
on storage.objects for delete to authenticated
using (
  bucket_id = 'uf-private-covers'
  and (select uf_private.has_role(array['owner']))
);
