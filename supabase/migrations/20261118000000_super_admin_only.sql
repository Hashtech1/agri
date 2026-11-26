-- Promote existing regular administrators before removing that role.
-- Re-running is safe: only rows still carrying the old role are changed.
begin;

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

commit;
