-- Structured agricultural knowledge for the Expert Portal.
-- Run after 20260103000000_admin_reminders_links.sql. Safe to run more than once.

-- ------------------------------------------------------------ roles
alter table public.users drop constraint if exists users_role_check;
alter table public.users add constraint users_role_check
    check (role in ('farmer', 'admin', 'super_admin', 'expert'));

-- Keep the existing model labels as the disease-key registry. Existing advice overrides are preserved.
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

-- ------------------------------------------------------------ sources and references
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

-- ------------------------------------------------------------ diagnostic guidance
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

-- ------------------------------------------------------------ treatments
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

-- ------------------------------------------------------------ prevention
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

-- ------------------------------------------------------------ expert-authored farming recommendations
-- Existing admin recommendation rows remain valid with these new optional columns unset.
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

-- ------------------------------------------------------------ append-only knowledge revision records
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

-- Match existing Supabase security posture: database access is through the Flask backend only.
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
