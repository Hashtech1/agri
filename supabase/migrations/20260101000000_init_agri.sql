-- Smart Agriculture: initial schema (migrated from SQLite)
-- Tables: users, reset_tokens, analyses
-- Safe to run more than once.

-- ---------------------------------------------------------------- users
create table if not exists public.users (
    id             bigint generated always as identity primary key,
    email          text        not null,
    name           text        not null,
    password_hash  text        not null,
    token_version  integer     not null default 0,
    created_at     timestamptz not null default now(),
    last_login_at  timestamptz
);
-- Case-insensitive unique email (replaces SQLite's COLLATE NOCASE)
create unique index if not exists users_email_lower_key on public.users (lower(email));

-- ---------------------------------------------------------------- password reset tokens
create table if not exists public.reset_tokens (
    id          bigint generated always as identity primary key,
    user_id     bigint      not null references public.users(id) on delete cascade,
    token_hash  text        not null unique,
    created_at  timestamptz not null default now(),
    expires_at  timestamptz not null,
    used_at     timestamptz
);
create index if not exists reset_tokens_user_idx on public.reset_tokens (user_id) where used_at is null;

-- ---------------------------------------------------------------- analysis history
-- user_id is NULL only when the app runs with AUTH_REQUIRED=0 (single-user demo mode).
create table if not exists public.analyses (
    id          bigint generated always as identity primary key,
    created_at  timestamptz not null default now(),
    kind        text        not null check (kind in ('disease', 'crop')),
    crop        text,
    title       text        not null,
    confidence  double precision,
    status      text,
    payload     jsonb       not null,
    user_id     bigint      references public.users(id) on delete cascade
);
create index if not exists analyses_user_id_idx on public.analyses (user_id, id desc);

-- ---------------------------------------------------------------- security
-- The Flask backend connects with the database owner role (the `postgres` user in the
-- connection string), which bypasses Row Level Security. Enabling RLS with NO policies and
-- revoking API-role grants means the public Supabase REST API (anon / authenticated keys)
-- can never read password hashes or farmers' history, even if the anon key leaks.
alter table public.users        enable row level security;
alter table public.reset_tokens enable row level security;
alter table public.analyses     enable row level security;

-- anon / authenticated exist on Supabase only; skip quietly on plain Postgres.
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'anon') then
        revoke all on public.users, public.reset_tokens, public.analyses from anon;
        revoke all on all sequences in schema public from anon;
    end if;
    if exists (select 1 from pg_roles where rolname = 'authenticated') then
        revoke all on public.users, public.reset_tokens, public.analyses from authenticated;
        revoke all on all sequences in schema public from authenticated;
    end if;
end $$;
