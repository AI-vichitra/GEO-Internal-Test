-- Configure SUPABASE_SECRET_KEY on the backend before applying this migration.
begin;
alter table public.users
  add column if not exists role text not null default 'user' check (role in ('user','admin')),
  add column if not exists is_active boolean not null default true,
  add column if not exists last_login timestamptz,
  add column if not exists deactivated_at timestamptz;

create table if not exists public.account_status_log (
  actor_id uuid not null,
  account_id uuid not null,
  is_active boolean not null,
  changed_at timestamptz not null default now()
);

revoke all on public.users, public.account_status_log from public, anon, authenticated;
grant select, insert, update on public.users to service_role;
grant insert on public.account_status_log to service_role;

create or replace function public.admin_user_stats()
returns jsonb language sql stable security invoker set search_path = '' as $$
  select jsonb_build_object(
    'total', count(*),
    'active', count(*) filter (where is_active),
    'deactivated', count(*) filter (where not is_active),
    'paid', count(*) filter (where subscription_status = 'active' and subscription_end > now()),
    'today', count(*) filter (where created_at >= date_trunc('day', now() at time zone 'UTC') at time zone 'UTC')
  ) from public.users;
$$;

create or replace function public.admin_set_status(actor uuid, target uuid, enabled boolean)
returns boolean language plpgsql security invoker set search_path = '' as $$
begin
  -- Protect all admins, including the caller, even during concurrent updates.
  perform 1 from public.users where id = actor and role = 'admin' and is_active for share;
  if not found then return false; end if;
  update public.users set is_active = enabled,
    deactivated_at = case when enabled then null else now() end,
    updated_at = now()
  where id = target and role = 'user' and is_active <> enabled;
  if not found then return false; end if;
  insert into public.account_status_log(actor_id, account_id, is_active)
    values(actor, target, enabled);
  return true;
end;
$$;

revoke all on function public.admin_user_stats(), public.admin_set_status(uuid,uuid,boolean)
  from public, anon, authenticated;
grant execute on function public.admin_user_stats(), public.admin_set_status(uuid,uuid,boolean)
  to service_role;
notify pgrst, 'reload schema';

-- Replace YOUR_ADMIN_EMAIL with the email of an existing trusted account.
do $$
declare
  admin_email constant text := 'YOUR_ADMIN_EMAIL';
  affected integer;
begin
  if position('@' in admin_email) = 0 then
    raise exception 'Set admin_email to a registered email before running setup';
  end if;
  update public.users set role = 'admin'
  where email = admin_email;
  get diagnostics affected = row_count;
  if affected <> 1 then
    raise exception 'Expected one matching account, found %', affected;
  end if;
  raise notice 'Admin role assigned to %', admin_email;
end;
$$;
commit;
