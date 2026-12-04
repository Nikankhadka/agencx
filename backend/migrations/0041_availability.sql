-- 0041_availability.sql - ticket 32 slice D: weekly availability windows and
-- absolute exceptions per pool.
--
-- A rule is a recurring weekly window in the pool's own timezone; an exception
-- is an absolute interval that blocks time or adds an extra window. Slots are
-- derived from rules + exceptions + current holds at read time and are never
-- persisted (D53). ``weekday`` is ISO: 0 = Monday through 6 = Sunday.

create table availability_rules (
  id              uuid primary key default gen_random_uuid(),
  tenant_id       uuid not null references tenants(id) on delete cascade,
  pool_id         uuid not null,
  weekday         smallint not null check (weekday between 0 and 6),
  starts_at       time not null,
  ends_at         time not null,
  timezone        text not null,
  effective_from  date,
  effective_to    date,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  check (starts_at < ends_at),
  foreign key (tenant_id, pool_id) references capacity_pools (tenant_id, id) on delete cascade
);
create index availability_rules_pool_idx on availability_rules (tenant_id, pool_id, weekday);

create table availability_exceptions (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references tenants(id) on delete cascade,
  pool_id     uuid not null,
  starts_at   timestamptz not null,
  ends_at     timestamptz not null,
  kind        text not null check (kind in ('blocked','extra')),
  note        text not null default '',
  created_at  timestamptz not null default now(),
  check (starts_at < ends_at),
  foreign key (tenant_id, pool_id) references capacity_pools (tenant_id, id) on delete cascade
);
create index availability_exceptions_pool_idx
  on availability_exceptions (tenant_id, pool_id, starts_at, ends_at);

-- Shape A everywhere: owner writes; customer reads because the storefront and
-- chat derive bookable times from both tables; staff has no surface here;
-- platform admin reads.
alter table availability_rules enable row level security;
alter table availability_rules force row level security;
create policy tenant_isolation on availability_rules for all
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'))
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy platform_admin_read on availability_rules for select
  using (app_is_platform_admin());
create trigger availability_rules_touch before update on availability_rules
  for each row execute function touch_updated_at();
grant select, insert, update, delete on availability_rules to wren_app;

alter table availability_exceptions enable row level security;
alter table availability_exceptions force row level security;
create policy tenant_isolation on availability_exceptions for all
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'))
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy platform_admin_read on availability_exceptions for select
  using (app_is_platform_admin());
grant select, insert, update, delete on availability_exceptions to wren_app;
