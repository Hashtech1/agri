-- =====================================================================================================================
--  Smart Agriculture: COMPLETE database schema for PostgreSQL
create table if not exists public.users (
    id             bigint generated always as identity primary key,
    email          text        not null,
    name           text        not null,
    password_hash  text        not null,                         -- never the password itself
    token_version  integer     not null default 0,               -- raised to sign a person out everywhere
    role           text        not null default 'farmer' check (role in ('farmer', 'super_admin', 'expert')),
    is_active      boolean     not null default true,            -- false = account disabled by an administrator
    created_at     timestamptz not null default now(),
    last_login_at  timestamptz
);
create unique index if not exists users_email_lower_key on public.users (lower(email));   -- one account per email, any case
create index        if not exists users_role_idx        on public.users (role);

-- Password-reset links (only a hash of the link is stored).
create table if not exists public.reset_tokens (
    id          bigint generated always as identity primary key,
    user_id     bigint      not null references public.users(id) on delete cascade,
    token_hash  text        not null unique,
    created_at  timestamptz not null default now(),
    expires_at  timestamptz not null,
    used_at     timestamptz
);
create index if not exists reset_tokens_user_idx on public.reset_tokens (user_id) where used_at is null;


-- ---------------------------------------------------------------------------------------------------------------------
--  2. FARMER PORTAL
-- ---------------------------------------------------------------------------------------------------------------------

-- Contact details, language and reminder choices of a farmer (one row per farmer).
create table if not exists public.farmer_profiles (
    user_id       bigint primary key references public.users(id) on delete cascade,
    phone         text,
    district      text,
    sector        text,
    language      text        not null default 'en',             -- 'en' or 'rw' (Kinyarwanda)
    notify_email  boolean     not null default true,
    notify_sms    boolean     not null default false,
    created_at    timestamptz not null default now(),
    updated_at    timestamptz not null default now()
);

create table if not exists public.farms (
    id            bigint generated always as identity primary key,
    user_id       bigint not null references public.users(id) on delete cascade,
    name          text   not null,
    district      text,
    sector        text,
    size_ha       double precision check (size_ha is null or size_ha >= 0),
    soil_type     text,
    water_source  text,
    notes         text,
    created_at    timestamptz not null default now()
);
create index if not exists farms_user_idx on public.farms (user_id);

-- "Crops" in the portal: one row = one crop planted on one farm.
create table if not exists public.plantings (
    id                     bigint generated always as identity primary key,
    user_id                bigint not null references public.users(id) on delete cascade,
    farm_id                bigint not null references public.farms(id) on delete cascade,
    crop                   text   not null,
    variety                text,
    area_ha                double precision check (area_ha is null or area_ha >= 0),
    planting_date          date   not null,
    expected_harvest_date  date,
    status                 text   not null default 'growing' check (status in ('planned', 'growing', 'harvested', 'failed')),
    notes                  text,
    created_at             timestamptz not null default now()
);
create index if not exists plantings_user_idx on public.plantings (user_id, farm_id);

create table if not exists public.activities (                   -- farm tasks: watering, spraying, weeding ...
    id           bigint generated always as identity primary key,
    user_id      bigint not null references public.users(id) on delete cascade,
    farm_id      bigint not null references public.farms(id) on delete cascade,
    planting_id  bigint references public.plantings(id) on delete set null,
    type         text   not null,
    title        text   not null,
    due_date     date   not null,
    done_at      timestamptz,                                    -- null = not done yet
    notes        text,
    created_at   timestamptz not null default now()
);
create index if not exists activities_user_idx on public.activities (user_id, due_date);

create table if not exists public.growth_records (
    id           bigint generated always as identity primary key,
    user_id      bigint not null references public.users(id) on delete cascade,
    planting_id  bigint not null references public.plantings(id) on delete cascade,
    recorded_on  date   not null,
    stage        text   not null,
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
    harvested_on  date   not null,
    quantity_kg   double precision not null check (quantity_kg >= 0),
    quality       text,
    price_per_kg  double precision check (price_per_kg is null or price_per_kg >= 0),
    notes         text,
    created_at    timestamptz not null default now()
);
create index if not exists harvests_user_idx on public.harvests (user_id, harvested_on);

-- Results of plant checks (disease photos) and crop recommendations. Photos themselves are never stored.
create table if not exists public.analyses (
    id           bigint generated always as identity primary key,
    created_at   timestamptz      not null default now(),
    kind         text             not null check (kind in ('disease', 'crop')),
    crop         text,
    title        text             not null,                      -- always the English disease name, so reports group together
    confidence   double precision,
    status       text,                                           -- confident / uncertain / unrecognised
    payload      jsonb            not null,                      -- the full result shown to the farmer
    user_id      bigint           references public.users(id) on delete cascade,
    planting_id  bigint           references public.plantings(id) on delete set null   -- the crop it was saved to
);
create index if not exists analyses_user_id_idx    on public.analyses (user_id, id desc);
create index if not exists analyses_planting_idx   on public.analyses (planting_id) where planting_id is not null;

-- In-app reminders. emailed_at / sms_at record that a reminder was delivered by that channel.
create table if not exists public.notifications (
    id          bigint generated always as identity primary key,
    user_id     bigint      not null references public.users(id) on delete cascade,
    kind        text        not null,
    title       text        not null,
    body        text,
    link        text,
    dedupe_key  text        not null,                            -- stops the same reminder being created twice
    read_at     timestamptz,
    emailed_at  timestamptz,
    sms_at      timestamptz,
    created_at  timestamptz not null default now(),
    unique (user_id, dedupe_key)
);
create index if not exists notifications_user_idx on public.notifications (user_id, read_at);


-- ---------------------------------------------------------------------------------------------------------------------
--  3. ADMIN CONSOLE, CATALOGS AND CONTENT
-- ---------------------------------------------------------------------------------------------------------------------

-- Every administrator action (who, what, when, from where).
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
create index if not exists audit_logs_action_idx  on public.audit_logs (action);

-- Promote existing accounts before removing the obsolete role.
with promoted as (
    update public.users
    set role = 'super_admin'
    where role = 'admin'
    returning id, email
)
insert into public.audit_logs (actor_email, action, target_type, target_id, detail)
select 'system', 'admin.role_migrated', 'user', id::text,
       jsonb_build_object('email', email, 'from', 'admin', 'to', 'super_admin')::text
from promoted;
alter table public.users drop constraint if exists users_role_check;
alter table public.users add constraint users_role_check
    check (role in ('farmer', 'super_admin', 'expert'));

-- Switches such as "registration open", announcement banner, reminder limits.
create table if not exists public.system_settings (
    key         text primary key,
    value       text        not null,
    updated_at  timestamptz not null default now(),
    updated_by  bigint
);

-- Administrator edits to the built-in disease advice (the files in knowledge/ remain the defaults).
create table if not exists public.disease_catalog (
    class_key   text primary key,
    data_en     text,
    data_rw     text,
    updated_at  timestamptz not null default now(),
    updated_by  bigint
);
insert into public.disease_catalog (class_key, updated_at)
values
    ('Anthracnose', now()),
    ('Aphids', now()),
    ('Fall_Armyworm', now()),
    ('Healthy', now()),
    ('Leaf_Curl_Virus', now()),
    ('Mites', now()),
    ('Mosaic_Virus', now()),
    ('Powdery_Mildew', now()),
    ('Shoot_and_Fruit_Borer', now()),
    ('Thrips', now())
on conflict (class_key) do nothing;

-- Crops farmers can choose, in English and Kinyarwanda.
create table if not exists public.crop_catalog (
    id                bigint generated always as identity primary key,
    key               text   not null unique,
    name_en           text   not null,
    name_rw           text,
    category          text,
    days_to_maturity  integer check (days_to_maturity is null or days_to_maturity between 1 and 1500),
    notes_en          text,
    notes_rw          text,
    requirements      text,                                      -- optional edited ideal ranges (JSON text)
    active            boolean     not null default true,
    created_at        timestamptz not null default now(),
    updated_at        timestamptz not null default now()
);

-- "Farming tips" articles shown to farmers.
create table if not exists public.knowledge_articles (
    id          bigint generated always as identity primary key,
    title_en    text   not null,
    title_rw    text,
    body_en     text   not null,
    body_rw     text,
    category    text,
    published   boolean     not null default false,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    created_by  bigint
);

-- Short advice shown on matching farmers' home page.
create table if not exists public.recommendations (
    id          bigint generated always as identity primary key,
    text_en     text   not null,
    text_rw     text,
    crop_key    text,                                            -- empty = every crop
    district    text,                                            -- empty = every district
    starts_on   date,
    ends_on     date,
    active      boolean     not null default true,
    created_at  timestamptz not null default now(),
    updated_at  timestamptz not null default now(),
    created_by  bigint
);

-- Notes an administrator keeps about each AI model file.
create table if not exists public.ai_models (
    file_name   text primary key,
    kind        text        not null,
    version     text,
    notes       text,
    updated_at  timestamptz not null default now(),
    updated_by  bigint
);

-- Expert-managed knowledge and agricultural references.
create table if not exists public.knowledge_sources (
    id             bigint generated always as identity primary key,
    title          text not null,
    organization   text,
    url            text,
    published_on   date,
    notes          text,
    created_by     bigint references public.users(id) on delete set null,
    updated_by     bigint references public.users(id) on delete set null,
    created_at     timestamptz not null default now(),
    updated_at     timestamptz not null default now()
);

create table if not exists public.diagnosis_knowledge (
    id                       bigint generated always as identity primary key,
    disease_key              text not null references public.disease_catalog(class_key) on delete restrict,
    crop_id                  bigint references public.crop_catalog(id) on delete set null,
    scientific_name          text,
    description              text not null,
    affected_parts           text not null default '[]',
    symptoms                 text not null default '[]',
    diagnostic_signs         text not null default '[]',
    disease_patterns         text not null default '[]',
    similar_diseases         text not null default '[]',
    differential_guidance   text,
    identification_guidance  text,
    difficult_conditions     text,
    source_id                bigint references public.knowledge_sources(id) on delete set null,
    active                   boolean not null default true,
    created_by               bigint references public.users(id) on delete set null,
    updated_by               bigint references public.users(id) on delete set null,
    created_at               timestamptz not null default now(),
    updated_at               timestamptz not null default now(),
    unique (disease_key, crop_id)
);
create index if not exists diagnosis_knowledge_lookup_idx
    on public.diagnosis_knowledge (disease_key, crop_id, active);

create table if not exists public.disease_treatments (
    id                       bigint generated always as identity primary key,
    disease_key              text not null references public.disease_catalog(class_key) on delete restrict,
    crop_id                  bigint references public.crop_catalog(id) on delete set null,
    treatment_name           text not null,
    treatment_type           text not null check (treatment_type in ('cultural', 'biological', 'chemical', 'other')),
    description              text not null,
    methods                  text not null default '[]',
    application_instructions text,
    precautions              text,
    when_to_apply            text,
    safety_information       text,
    source_id                bigint references public.knowledge_sources(id) on delete set null,
    active                   boolean not null default true,
    created_by               bigint references public.users(id) on delete set null,
    updated_by               bigint references public.users(id) on delete set null,
    created_at               timestamptz not null default now(),
    updated_at               timestamptz not null default now(),
    check (treatment_type <> 'chemical' or
           (nullif(btrim(safety_information), '') is not null and source_id is not null))
);
create index if not exists disease_treatments_lookup_idx
    on public.disease_treatments (disease_key, crop_id, active);

create table if not exists public.disease_preventions (
    id             bigint generated always as identity primary key,
    disease_key    text not null references public.disease_catalog(class_key) on delete restrict,
    crop_id        bigint references public.crop_catalog(id) on delete set null,
    category       text not null check (category in (
                       'field_sanitation', 'healthy_planting_material', 'crop_rotation', 'monitoring',
                       'spacing', 'farm_hygiene', 'transmission_prevention', 'resistant_varieties', 'other'
                   )),
    title          text not null,
    guidance       text not null,
    growth_stage   text,
    conditions     text not null default '{}',
    source_id      bigint references public.knowledge_sources(id) on delete set null,
    active         boolean not null default true,
    created_by     bigint references public.users(id) on delete set null,
    updated_by     bigint references public.users(id) on delete set null,
    created_at     timestamptz not null default now(),
    updated_at     timestamptz not null default now()
);
create index if not exists disease_preventions_lookup_idx
    on public.disease_preventions (disease_key, crop_id, active);

alter table public.recommendations add column if not exists category text
    check (category is null or category in ('irrigation', 'fertilizer', 'crop_management'));
alter table public.recommendations add column if not exists crop_id bigint
    references public.crop_catalog(id) on delete set null;
alter table public.recommendations add column if not exists growth_stage text;
alter table public.recommendations add column if not exists environmental_conditions text not null default '{}';
alter table public.recommendations add column if not exists source_id bigint
    references public.knowledge_sources(id) on delete set null;
alter table public.recommendations add column if not exists updated_by bigint
    references public.users(id) on delete set null;
create index if not exists recommendations_expert_lookup_idx
    on public.recommendations (category, crop_id, active);

create table if not exists public.knowledge_revisions (
    id             bigint generated always as identity primary key,
    entity_type    text not null check (entity_type in (
                       'knowledge_sources', 'diagnosis_knowledge', 'disease_treatments',
                       'disease_preventions', 'recommendations'
                   )),
    entity_id      bigint not null,
    action         text not null check (action in ('created', 'updated', 'deactivated')),
    snapshot       text not null,
    actor_id       bigint references public.users(id) on delete set null,
    created_at     timestamptz not null default now()
);
create index if not exists knowledge_revisions_entity_idx
    on public.knowledge_revisions (entity_type, entity_id, id desc);

alter table public.knowledge_sources enable row level security;
alter table public.diagnosis_knowledge enable row level security;
alter table public.disease_treatments enable row level security;
alter table public.disease_preventions enable row level security;
alter table public.knowledge_revisions enable row level security;

do $$
declare r text;
begin
    foreach r in array array['anon', 'authenticated'] loop
        if exists (select 1 from pg_roles where rolname = r) then
            execute format(
                'revoke all on public.knowledge_sources, public.diagnosis_knowledge, public.disease_treatments, '
                'public.disease_preventions, public.knowledge_revisions from %I', r);
            execute format('revoke all on all sequences in schema public from %I', r);
        end if;
    end loop;
end $$;


-- ---------------------------------------------------------------------------------------------------------------------
--  4. ACCESS FOR THE APPLICATION USER
--  If you run this file as a different user than the one the system connects with (for example you run it as
--  "postgres" but the system connects as "agri_app"), the application user needs permission on the tables.
--  This block does that automatically when a role named agri_app exists (see database/00_create_database.sql).
--  Using another name? Change agri_app below, or run the GRANT lines yourself.
-- ---------------------------------------------------------------------------------------------------------------------
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'agri_app') then
        grant usage on schema public to agri_app;
        grant select, insert, update, delete on all tables in schema public to agri_app;
        grant usage, select on all sequences in schema public to agri_app;
    end if;
end $$;

-- Done. Check with:  select count(*) from information_schema.tables where table_schema = 'public';   -- expect 22
