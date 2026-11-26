-- =====================================================================================================================
--  Smart Agriculture: ready-made queries for pgAdmin (Query Tool on your agri_db database)
--
--  HOW TO USE: do NOT press Execute on the whole file. Select ONE query (highlight it with the mouse, from its first
--  word to its semicolon) and press F5 (Execute). Only the highlighted text runs.
--  Queries that CHANGE data say CHANGES DATA. Replace the example values (in quotes) before running them.
-- =====================================================================================================================


-- =====================================================================================================================
--  A. HEALTH CHECK
-- =====================================================================================================================

-- A1. How many rows are in every table
select 'users' as table_name, count(*) as rows from users
union all select 'farmer_profiles', count(*) from farmer_profiles
union all select 'farms', count(*) from farms
union all select 'plantings (crops)', count(*) from plantings
union all select 'activities (tasks)', count(*) from activities
union all select 'growth_records', count(*) from growth_records
union all select 'harvests', count(*) from harvests
union all select 'analyses (plant checks + crop advice)', count(*) from analyses
union all select 'notifications', count(*) from notifications
union all select 'reset_tokens', count(*) from reset_tokens
union all select 'audit_logs', count(*) from audit_logs
union all select 'system_settings', count(*) from system_settings
union all select 'crop_catalog', count(*) from crop_catalog
union all select 'disease_catalog (edited advice)', count(*) from disease_catalog
union all select 'knowledge_articles', count(*) from knowledge_articles
union all select 'recommendations', count(*) from recommendations
union all select 'ai_models (notes)', count(*) from ai_models
order by 1;

-- A2. Size of each table on disk
select relname as table_name, pg_size_pretty(pg_total_relation_size(relid)) as size
from pg_catalog.pg_statio_user_tables
order by pg_total_relation_size(relid) desc;

-- A3. Size of the whole database
select pg_size_pretty(pg_database_size(current_database())) as database_size;


-- =====================================================================================================================
--  B. PEOPLE (farmers and administrators)
-- =====================================================================================================================

-- B1. Newest farmers
select u.id, u.name, u.email, p.phone, p.district, p.language, u.is_active, u.created_at, u.last_login_at
from users u left join farmer_profiles p on p.user_id = u.id
where u.role = 'farmer'
order by u.id desc
limit 50;

-- B2. Find a farmer by name, email or phone (change the word between the % signs)
select u.id, u.name, u.email, p.phone, p.district, u.is_active
from users u left join farmer_profiles p on p.user_id = u.id
where u.name ilike '%grace%' or u.email ilike '%grace%' or p.phone like '%788%';

-- B3. CHANGES DATA. Disable an account and sign the person out everywhere
update users set is_active = false, token_version = token_version + 1 where email = 'farmer@example.com';

-- B4. CHANGES DATA. Enable an account again
update users set is_active = true where email = 'farmer@example.com';

-- B5. CHANGES DATA. Promote an existing account to Super Administrator (use 'farmer' to remove access)
update users set role = 'super_admin' where email = 'farmer@example.com';

-- B6. All Super Administrators
select id, name, email, role, is_active, last_login_at from users where role = 'super_admin' order by id;

-- B7. Farmers who registered but never signed in, and farmers silent for 90 days
select id, name, email, created_at, last_login_at
from users
where role = 'farmer' and (last_login_at is null or last_login_at < now() - interval '90 days')
order by created_at;

-- B8. Farmers who have not registered any farm yet
select u.id, u.name, u.email, u.created_at
from users u
where u.role = 'farmer' and not exists (select 1 from farms f where f.user_id = u.id)
order by u.created_at desc;

-- B9. CHANGES DATA. Delete a farmer and EVERYTHING they own (farms, crops, tasks, notes, harvests, plant checks). Cannot be undone.
delete from users where email = 'farmer@example.com' and role = 'farmer';

-- B10. CHANGES DATA. Clean out expired password-reset links
delete from reset_tokens where expires_at < now() - interval '7 days';

-- (Passwords cannot be set in SQL because they are stored as hashes. Use:
--   python scripts/create_admin.py --email you@example.org --reset-password )


-- =====================================================================================================================
--  C. FARMS, CROPS, TASKS AND HARVESTS
-- =====================================================================================================================

-- C1. Farms by district
select coalesce(district, 'Not given') as district, count(*) as farms, count(distinct user_id) as farmers, round(sum(size_ha)::numeric, 1) as hectares
from farms group by 1 order by farms desc;

-- C2. What is being grown now
select lower(crop) as crop, count(*) as plantings, round(coalesce(sum(area_ha), 0)::numeric, 2) as hectares
from plantings where status = 'growing' group by 1 order by plantings desc;

-- C3. Harvest and income per crop this year
select lower(p.crop) as crop, count(*) as harvests, sum(h.quantity_kg) as kg, sum(h.quantity_kg * coalesce(h.price_per_kg, 0)) as income
from harvests h join plantings p on p.id = h.planting_id
where h.harvested_on >= date_trunc('year', current_date)
group by 1 order by kg desc;

-- C4. Overdue tasks per farmer
select u.name, u.email, count(*) as overdue_tasks
from activities a join users u on u.id = a.user_id
where a.done_at is null and a.due_date < current_date
group by u.name, u.email order by overdue_tasks desc;

-- C5. Crops due for harvest in the next 14 days
select u.name, f.name as farm, p.crop, p.expected_harvest_date
from plantings p join farms f on f.id = p.farm_id join users u on u.id = p.user_id
where p.status = 'growing' and p.expected_harvest_date between current_date and current_date + 14
order by p.expected_harvest_date;

-- C6. One farmer's farms and crops (change the email)
select f.name as farm, f.district, p.crop, p.status, p.planting_date, p.expected_harvest_date
from users u join farms f on f.user_id = u.id left join plantings p on p.farm_id = f.id
where u.email = 'farmer@example.com'
order by f.name, p.planting_date;


-- =====================================================================================================================
--  D. PLANT CHECKS (AI DISEASE DETECTION)
-- =====================================================================================================================

-- D1. Plant checks per day, last 30 days
select created_at::date as day, count(*) as checks
from analyses where kind = 'disease' and created_at >= now() - interval '30 days'
group by 1 order by 1;

-- D2. Most common problems found, last 30 days
select title as problem, count(*) as times, round(avg(confidence)::numeric, 2) as average_confidence
from analyses
where kind = 'disease' and status <> 'unrecognised' and created_at >= now() - interval '30 days'
group by title order by times desc;

-- D3. How often the model was confident, unsure or did not recognise the photo
select status, count(*) as checks, round(100.0 * count(*) / sum(count(*)) over (), 1) as percent
from analyses where kind = 'disease' group by status order by checks desc;

-- D4. Model confidence spread (many low values can mean poor photos or diseases the model does not know)
select case when confidence < 0.5 then '0-50%' when confidence < 0.7 then '50-70%' when confidence < 0.85 then '70-85%' else '85-100%' end as confidence,
       count(*) as checks
from analyses where kind = 'disease' group by 1 order by 1;

-- D5. Checks saved to a crop record versus not
select (planting_id is not null) as saved_to_a_crop, count(*) as checks from analyses where kind = 'disease' group by 1;

-- D6. Checks by district (the farmer's district)
select coalesce(p.district, 'Not given') as district, count(*) as checks
from analyses a left join farmer_profiles p on p.user_id = a.user_id
where a.kind = 'disease' group by 1 order by checks desc;

-- D7. Latest plant checks with the farmer and crop
select a.created_at, u.name as farmer, a.title as result, round(a.confidence::numeric, 2) as confidence, a.status, pl.crop as saved_to_crop
from analyses a left join users u on u.id = a.user_id left join plantings pl on pl.id = a.planting_id
where a.kind = 'disease' order by a.id desc limit 50;

-- D8. How many crop recommendations were requested per month
select date_trunc('month', created_at)::date as month, count(*) as requests from analyses where kind = 'crop' group by 1 order by 1;


-- =====================================================================================================================
--  E. REMINDERS (EMAIL AND SMS)
-- =====================================================================================================================

-- E1. Reminders waiting to be emailed or texted (last 2 days, still unread)
select u.email, n.kind, n.title, n.created_at, n.emailed_at, n.sms_at
from notifications n join users u on u.id = n.user_id
where n.read_at is null and n.created_at >= now() - interval '2 days' and (n.emailed_at is null or n.sms_at is null)
order by n.id desc;

-- E2. Reminders delivered per day
select coalesce(emailed_at, sms_at)::date as day, count(emailed_at) as emails, count(sms_at) as sms
from notifications where emailed_at is not null or sms_at is not null group by 1 order by 1 desc;

-- E3. Farmers who asked for SMS reminders
select u.name, u.email, p.phone, p.language from farmer_profiles p join users u on u.id = p.user_id where p.notify_sms order by u.name;


-- =====================================================================================================================
--  F. ADMIN CONSOLE DATA
-- =====================================================================================================================

-- F1. Latest administrator actions
select created_at, actor_email, action, target_type, target_id, detail, ip from audit_logs order by id desc limit 100;

-- F2. What each administrator did in the last 30 days
select actor_email, action, count(*) as times from audit_logs where created_at >= now() - interval '30 days' group by 1, 2 order by 1, 3 desc;

-- F3. Current settings (anything not listed uses its default)
select key, value, updated_at from system_settings where key not like '%last_run' order by key;

-- F4. CHANGES DATA. Set the announcement banner shown to farmers
insert into system_settings (key, value) values ('announcement_en', 'Planting season has started.')
on conflict (key) do update set value = excluded.value, updated_at = now();

-- F5. CHANGES DATA. Close (0) or open (1) new registrations
insert into system_settings (key, value) values ('registration_open', '0')
on conflict (key) do update set value = excluded.value, updated_at = now();

-- F6. The crop catalog
select key, name_en, name_rw, category, days_to_maturity, active from crop_catalog order by name_en;

-- F7. CHANGES DATA. Hide a crop from farmers (set true to show it again)
update crop_catalog set active = false, updated_at = now() where key = 'jute';

-- F8. Recommendations and articles
select id, text_en, crop_key, district, starts_on, ends_on, active from recommendations order by id desc;
select id, title_en, category, published, updated_at from knowledge_articles order by id desc;

-- F9. Which disease advice has been edited by an administrator
select class_key, (data_en is not null) as english_edited, (data_rw is not null) as kinyarwanda_edited, updated_at from disease_catalog order by class_key;

-- F10. CHANGES DATA. Go back to the built-in advice for one disease
delete from disease_catalog where class_key = 'Aphids';


-- =====================================================================================================================
--  G. MAINTENANCE
-- =====================================================================================================================

-- G1. CHANGES DATA. Remove reminders that were read more than 90 days ago
delete from notifications where read_at < now() - interval '90 days';

-- G2. Safety check: two accounts with the same email in different capital letters (should return no rows)
select lower(email) as email, count(*) from users group by 1 having count(*) > 1;

-- G3. CHANGES DATA. After importing data with its own ids, move every id counter past the highest id.
--     (The copy script scripts/migrate_sqlite_to_supabase.py already does this for you.)
do $$
declare t text;
begin
    for t in select table_name from information_schema.columns
             where table_schema = 'public' and column_name = 'id' and is_identity = 'YES' loop
        execute format('select setval(pg_get_serial_sequence(%L, ''id''), coalesce((select max(id) from %I), 0) + 1, false)', 'public.' || t, t);
    end loop;
end $$;

-- G4. Tidy up and refresh statistics. Run this one ALONE, it cannot run together with other queries.
-- vacuum analyze;

-- G5. BACKUP (not SQL). In pgAdmin: right-click agri_db > Backup... > Format "Custom". Or in a terminal:
--       pg_dump -h localhost -U agri_app -d agri_db -F c -f agri_backup.dump
--     RESTORE into an empty database:
--       pg_restore -h localhost -U agri_app -d agri_db --no-owner agri_backup.dump


-- =====================================================================================================================
--  H. STRUCTURE (to understand the database)
-- =====================================================================================================================

-- H1. Every table and column
select table_name, ordinal_position as no, column_name, data_type, is_nullable, column_default
from information_schema.columns where table_schema = 'public' order by table_name, ordinal_position;

-- H2. How the tables connect (foreign keys)
select conrelid::regclass as table_name, conname as constraint_name, pg_get_constraintdef(oid) as definition
from pg_constraint where contype = 'f' and connamespace = 'public'::regnamespace order by 1, 2;

-- H3. Indexes
select tablename, indexname, indexdef from pg_indexes where schemaname = 'public' order by 1, 2;
