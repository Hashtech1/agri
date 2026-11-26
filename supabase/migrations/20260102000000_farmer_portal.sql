-- Farmer portal tables. Run after 20260101000000_init_agri.sql. Safe to run more than once.
-- Tables: farmer_profiles, farms, plantings, activities, growth_records, harvests, notifications

create table if not exists public.farmer_profiles (
    user_id     bigint primary key references public.users(id) on delete cascade,
    phone       text,
    district    text,
    sector      text,
    language    text not null default 'en',
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now()
);

create table if not exists public.farms (
    id            bigint generated always as identity primary key,
    user_id       bigint not null references public.users(id) on delete cascade,
    name          text not null,
    district      text,
    sector        text,
    size_ha       double precision check (size_ha is null or size_ha >= 0),
    soil_type     text,
    water_source  text,
    notes         text,
    created_at    timestamptz not null default now()
);
create index if not exists farms_user_idx on public.farms (user_id);

-- "Crops" in the portal. One row = one crop planted on one farm.
create table if not exists public.plantings (
    id                     bigint generated always as identity primary key,
    user_id                bigint not null references public.users(id) on delete cascade,
    farm_id                bigint not null references public.farms(id) on delete cascade,
    crop                   text not null,
    variety                text,
    area_ha                double precision check (area_ha is null or area_ha >= 0),
    planting_date          date not null,
    expected_harvest_date  date,
    status                 text not null default 'growing' check (status in ('planned','growing','harvested','failed')),
    notes                  text,
    created_at             timestamptz not null default now()
);
create index if not exists plantings_user_idx on public.plantings (user_id, farm_id);

create table if not exists public.activities (
    id           bigint generated always as identity primary key,
    user_id      bigint not null references public.users(id) on delete cascade,
    farm_id      bigint not null references public.farms(id) on delete cascade,
    planting_id  bigint references public.plantings(id) on delete set null,
    type         text not null,
    title        text not null,
    due_date     date not null,
    done_at      timestamptz,
    notes        text,
    created_at   timestamptz not null default now()
);
create index if not exists activities_user_idx on public.activities (user_id, due_date);

create table if not exists public.growth_records (
    id           bigint generated always as identity primary key,
    user_id      bigint not null references public.users(id) on delete cascade,
    planting_id  bigint not null references public.plantings(id) on delete cascade,
    recorded_on  date not null,
    stage        text not null,
    height_cm    double precision check (height_cm is null or height_cm >= 0),
    health       text,
    notes        text,
    created_at   timestamptz not null default now()
);
create index if not exists growth_planting_idx on public.growth_records (planting_id, recorded_on);

create table if not exists public.harvests (
    id            bigint generated always as identity primary key,
    user_id       bigint not null references public.users(id) on delete cascade,
    planting_id   bigint not null references public.plantings(id) on delete cascade,
    harvested_on  date not null,
    quantity_kg   double precision not null check (quantity_kg >= 0),
    quality       text,
    price_per_kg  double precision check (price_per_kg is null or price_per_kg >= 0),
    notes         text,
    created_at    timestamptz not null default now()
);
create index if not exists harvests_user_idx on public.harvests (user_id, harvested_on);

create table if not exists public.notifications (
    id          bigint generated always as identity primary key,
    user_id     bigint not null references public.users(id) on delete cascade,
    kind        text not null,
    title       text not null,
    body        text,
    link        text,
    dedupe_key  text not null,
    read_at     timestamptz,
    created_at  timestamptz not null default now(),
    unique (user_id, dedupe_key)
);
create index if not exists notifications_user_idx on public.notifications (user_id, read_at);

-- Security: same model as the first migration. The Flask server connects as the database owner;
-- the public Supabase API keys get no access at all.
alter table public.farmer_profiles enable row level security;
alter table public.farms           enable row level security;
alter table public.plantings       enable row level security;
alter table public.activities      enable row level security;
alter table public.growth_records  enable row level security;
alter table public.harvests        enable row level security;
alter table public.notifications   enable row level security;

do $$
declare r text;
begin
    foreach r in array array['anon', 'authenticated'] loop
        if exists (select 1 from pg_roles where rolname = r) then
            execute format('revoke all on public.farmer_profiles, public.farms, public.plantings, public.activities, '
                           'public.growth_records, public.harvests, public.notifications from %I', r);
            execute format('revoke all on all sequences in schema public from %I', r);
        end if;
    end loop;
end $$;
