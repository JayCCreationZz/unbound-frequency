-- UNBOUND FREQUENCY / Private Management Hub
-- Apply in the Supabase SQL Editor of a PRIVATE project.
-- No actual personal data or API secrets belong in GitHub.
-- The public project key is safe in browser ONLY with these RLS controls.

create schema if not exists uf_private;

create table if not exists public.uf_staff (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null check(role in ('owner','editor','reviewer')),
  added_at timestamptz not null default now()
);

-- Roles must be resolved outside exposed API schemas to avoid RLS recursion.
create or replace function uf_private.has_role(allowed_roles text[])
returns boolean
language sql
stable
security definer
set search_path=''
as $$
  select exists (
    select 1 from public.uf_staff m
    where m.user_id=(select auth.uid())
      and m.role=any(allowed_roles)
  );
$$;

revoke all on function uf_private.has_role(text[]) from public, anon;
grant usage on schema uf_private to authenticated;
grant execute on function uf_private.has_role(text[]) to authenticated;

create table if not exists public.uf_managed_artists (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique check(length(slug) between 2 and 120),
  name text not null check(length(name) between 2 and 200),
  genre text not null default '',
  status text not null default 'development' check(status in ('official','development','archived')),
  owner_notes text not null default '',
  public_profile_url text,
  updated_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create table if not exists public.uf_managed_releases (
  id uuid primary key default gen_random_uuid(),
  artist_id uuid not null references public.uf_managed_artists(id) on delete cascade,
  title text not null check(length(title) between 1 and 240),
  release_kind text not null default 'single' check(release_kind in ('single','ep','album','other')),
  status text not null default 'planning' check(status in ('planning','recording','mixing','submitted','scheduled','released','on_hold')),
  planned_date date,
  distributor text not null default '',
  distribution_url text,
  cover_path text,
  private_notes text not null default '',
  updated_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create table if not exists public.uf_artist_applications (
  id uuid primary key default gen_random_uuid(),
  artist_name text not null check(length(artist_name) between 1 and 200),
  contact_name text not null default '',
  contact_email text not null default '',
  country text not null default '',
  genre text not null default '',
  music_url text,
  social_url text,
  artist_message text not null default '',
  source text not null default 'manual' check(source in ('manual','formspree_verified')),
  status text not null default 'received' check(status in ('received','listening','shortlisted','accepted','declined','closed')),
  internal_notes text not null default '',
  updated_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create table if not exists public.uf_management_tasks (
  id uuid primary key default gen_random_uuid(),
  title text not null check(length(title) between 1 and 250),
  description text not null default '',
  assigned_to uuid references auth.users(id) on delete set null,
  related_artist_id uuid references public.uf_managed_artists(id) on delete set null,
  due_date date,
  status text not null default 'todo' check(status in ('todo','in_progress','blocked','done')),
  priority text not null default 'normal' check(priority in ('low','normal','high')),
  created_by uuid references auth.users(id) on delete set null default auth.uid(),
  updated_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

create table if not exists public.uf_management_audit (
  id bigint generated always as identity primary key,
  actor_id uuid,
  entity_table text not null,
  entity_id uuid,
  action text not null,
  at timestamptz not null default now()
);

-- Security-first API permissions. No anonymous data access.
revoke all on public.uf_staff, public.uf_managed_artists, public.uf_managed_releases,
 public.uf_artist_applications, public.uf_management_tasks, public.uf_management_audit from anon;
grant select on public.uf_staff to authenticated;
grant select,insert,update,delete on public.uf_managed_artists,public.uf_managed_releases,
 public.uf_artist_applications,public.uf_management_tasks to authenticated;
grant select on public.uf_management_audit to authenticated;

alter table public.uf_staff enable row level security;
alter table public.uf_managed_artists enable row level security;
alter table public.uf_managed_releases enable row level security;
alter table public.uf_artist_applications enable row level security;
alter table public.uf_management_tasks enable row level security;
alter table public.uf_management_audit enable row level security;

create policy "uf staff self read" on public.uf_staff
  for select to authenticated
  using ((select auth.uid())=user_id);

create policy "uf artists readable by staff" on public.uf_managed_artists
  for select to authenticated
  using ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf artists insert editorial" on public.uf_managed_artists
  for insert to authenticated
  with check ((select uf_private.has_role(array['owner','editor'])));
create policy "uf artists update editorial" on public.uf_managed_artists
  for update to authenticated
  using ((select uf_private.has_role(array['owner','editor'])))
  with check ((select uf_private.has_role(array['owner','editor'])));
create policy "uf artists delete owner" on public.uf_managed_artists
  for delete to authenticated
  using ((select uf_private.has_role(array['owner'])));

create policy "uf releases readable by staff" on public.uf_managed_releases
  for select to authenticated
  using ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf releases insert editorial" on public.uf_managed_releases
  for insert to authenticated
  with check ((select uf_private.has_role(array['owner','editor'])));
create policy "uf releases update editorial" on public.uf_managed_releases
  for update to authenticated
  using ((select uf_private.has_role(array['owner','editor'])))
  with check ((select uf_private.has_role(array['owner','editor'])));
create policy "uf releases delete owner" on public.uf_managed_releases
  for delete to authenticated
  using ((select uf_private.has_role(array['owner'])));

create policy "uf applications read staff" on public.uf_artist_applications
  for select to authenticated
  using ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf applications insert staff" on public.uf_artist_applications
  for insert to authenticated
  with check ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf applications update staff" on public.uf_artist_applications
  for update to authenticated
  using ((select uf_private.has_role(array['owner','editor','reviewer'])))
  with check ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf applications delete owner" on public.uf_artist_applications
  for delete to authenticated
  using ((select uf_private.has_role(array['owner'])));

create policy "uf tasks read staff" on public.uf_management_tasks
  for select to authenticated
  using ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf tasks insert staff" on public.uf_management_tasks
  for insert to authenticated
  with check ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf tasks update staff" on public.uf_management_tasks
  for update to authenticated
  using ((select uf_private.has_role(array['owner','editor','reviewer'])))
  with check ((select uf_private.has_role(array['owner','editor','reviewer'])));
create policy "uf tasks delete owner" on public.uf_management_tasks
  for delete to authenticated
  using ((select uf_private.has_role(array['owner'])));

create policy "uf audit read owner" on public.uf_management_audit
  for select to authenticated
  using ((select uf_private.has_role(array['owner'])));

-- Store action metadata only, never applicant message text or secret notes.
create or replace function uf_private.log_mutation()
returns trigger
language plpgsql
security definer
set search_path=''
as $$
begin
  insert into public.uf_management_audit(actor_id,entity_table,entity_id,action)
  values ((select auth.uid()),tg_table_name,
    case when tg_op='DELETE' then old.id else new.id end,tg_op);
  if tg_op = 'DELETE' then
    return old;
  end if;
  return new;
end;
$$;
revoke all on function uf_private.log_mutation() from public, anon, authenticated;

create trigger uf_artists_audit after insert or update or delete on public.uf_managed_artists
 for each row execute function uf_private.log_mutation();
create trigger uf_releases_audit after insert or update or delete on public.uf_managed_releases
 for each row execute function uf_private.log_mutation();
create trigger uf_applications_audit after insert or update or delete on public.uf_artist_applications
 for each row execute function uf_private.log_mutation();
create trigger uf_tasks_audit after insert or update or delete on public.uf_management_tasks
 for each row execute function uf_private.log_mutation();

create index if not exists uf_releases_artist_idx on public.uf_managed_releases(artist_id);
create index if not exists uf_applications_status_idx on public.uf_artist_applications(status);
create index if not exists uf_tasks_status_idx on public.uf_management_tasks(status);
create index if not exists uf_audit_at_idx on public.uf_management_audit(at desc);

-- INITIAL OWNER (RUN MANUALLY AFTER AUTH USER IS CREATED):
-- Change the address to the actual login email shown in Supabase Authentication > Users.
-- insert into public.uf_staff(user_id,role)
-- select id,'owner' from auth.users where email='YOUR-OWNER-EMAIL'
-- on conflict(user_id) do update set role='owner';
--
-- Never enable open registration on the management hub.
-- Require strong authentication, MFA where available, and email verification.
