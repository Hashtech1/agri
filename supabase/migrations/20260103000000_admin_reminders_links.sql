-- Admin portal, reminders (email + SMS), plant-check-to-crop links, catalogs, audit log, settings.
-- Run after 20260102000000_farmer_portal.sql. Safe to run more than once.

-- ------------------------------------------------------------ users: roles and disabling
alter table public.users add column if not exists role text not null default 'farmer';
alter table public.users add column if not exists is_active boolean not null default true;
do $$ begin
    if not exists (select 1 from pg_constraint where conname = 'users_role_check') then
        alter table public.users add constraint users_role_check check (role in ('farmer', 'admin', 'super_admin'));
    end if;
end $$;
create index if not exists users_role_idx on public.users (role);

-- ------------------------------------------------------------ reminder preferences and delivery tracking
alter table public.farmer_profiles add column if not exists notify_email boolean not null default true;
alter table public.farmer_profiles add column if not exists notify_sms boolean not null default false;
alter table public.notifications add column if not exists emailed_at timestamptz;
alter table public.notifications add column if not exists sms_at timestamptz;

-- ------------------------------------------------------------ plant check -> crop record
alter table public.analyses add column if not exists planting_id bigint references public.plantings(id) on delete set null;
create index if not exists analyses_planting_idx on public.analyses (planting_id) where planting_id is not null;

-- ------------------------------------------------------------ audit log and settings
create table if not exists public.audit_logs (
    id           bigint generated always as identity primary key,
    created_at   timestamptz not null default now(),
    actor_id     bigint,
    actor_email  text,
    action       text not null,
    target_type  text,
    target_id    text,
    detail       text,
    ip           text
);
create index if not exists audit_logs_created_idx on public.audit_logs (created_at desc);
create index if not exists audit_logs_action_idx on public.audit_logs (action);

create table if not exists public.system_settings (
    key         text primary key,
    value       text not null,
    updated_at  timestamptz not null default now(),
    updated_by  bigint
);

-- ------------------------------------------------------------ catalogs and content managed by admins
-- Edits to the built-in disease advice (the files in knowledge/ stay as the defaults).
create table if not exists public.disease_catalog (
    class_key   text primary key,
    data_en     text,
    data_rw     text,
    updated_at  timestamptz not null default now(),
    updated_by  bigint
);

create table if not exists public.crop_catalog (
    id                bigint generated always as identity primary key,
    key               text not null unique,
    name_en           text not null,
    name_rw           text,
    category          text,
    days_to_maturity  integer check (days_to_maturity is null or days_to_maturity between 1 and 1500),
    notes_en          text,
    notes_rw          text,
    requirements      text,
    active            boolean not null default true,
    created_at        timestamptz not null default now(),
    updated_at        timestamptz not null default now()
);

create table if not exists public.knowledge_articles (
    id          bigint generated always as identity primary key,
    title_en    text not null,
    title_rw    text,
    body_en     text not null,
    body_rw     text,
    category    text,
    published   boolean not null default false,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    created_by  bigint
);

create table if not exists public.recommendations (
    id          bigint generated always as identity primary key,
    text_en     text not null,
    text_rw     text,
    crop_key    text,
    district    text,
    starts_on   date,
    ends_on     date,
    active      boolean not null default true,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    created_by  bigint
);

create table if not exists public.ai_models (
    file_name   text primary key,
    kind        text not null,
    version     text,
    notes       text,
    updated_at  timestamptz not null default now(),
    updated_by  bigint
);

-- ------------------------------------------------------------ security (same model as before)
alter table public.audit_logs         enable row level security;
alter table public.system_settings    enable row level security;
alter table public.disease_catalog    enable row level security;
alter table public.crop_catalog       enable row level security;
alter table public.knowledge_articles enable row level security;
alter table public.recommendations    enable row level security;
alter table public.ai_models          enable row level security;

do $$
declare r text;
begin
    foreach r in array array['anon', 'authenticated'] loop
        if exists (select 1 from pg_roles where rolname = r) then
            execute format('revoke all on public.audit_logs, public.system_settings, public.disease_catalog, '
                           'public.crop_catalog, public.knowledge_articles, public.recommendations, public.ai_models from %I', r);
            execute format('revoke all on all sequences in schema public from %I', r);
        end if;
    end loop;
end $$;
