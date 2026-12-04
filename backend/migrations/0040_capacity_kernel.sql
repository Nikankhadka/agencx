-- 0040_capacity_kernel.sql - ticket 32 slice C: capacity pools, the offering
-- requirement links, the hold lifecycle, and the stock adjustment ledger.
--
-- One hold lifecycle covers stock, kitchen throughput, fixed slots, and
-- resources: reserve writes held rows, commit marks them committed, and a
-- release before or after commit marks them released. A booking is an order
-- with a time; there is no separate bookings table (D52).

create table capacity_pools (
  id              uuid primary key default gen_random_uuid(),
  tenant_id       uuid not null references tenants(id) on delete cascade,
  kind            text not null check (kind in ('stock','throughput','slot','resource')),
  name            text not null,
  offering_id     uuid,
  location_key    text not null default 'default',
  capacity        integer not null check (capacity >= 0),
  bucket_minutes  integer check (bucket_minutes is null or bucket_minutes > 0),
  timezone        text,
  active          boolean not null default true,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  unique (tenant_id, id),
  foreign key (tenant_id, offering_id) references offerings (tenant_id, id) on delete cascade
);
create index capacity_pools_tenant_kind_idx on capacity_pools (tenant_id, kind, active);

create table offering_capacity_requirements (
  id                 uuid primary key default gen_random_uuid(),
  tenant_id          uuid not null references tenants(id) on delete cascade,
  offering_id        uuid not null,
  pool_id            uuid not null,
  quantity_per_unit  integer not null default 0 check (quantity_per_unit >= 0),
  per_order          integer not null default 0 check (per_order >= 0),
  created_at         timestamptz not null default now(),
  unique (tenant_id, offering_id, pool_id),
  check (quantity_per_unit > 0 or per_order > 0),
  foreign key (tenant_id, offering_id) references offerings (tenant_id, id) on delete cascade,
  foreign key (tenant_id, pool_id) references capacity_pools (tenant_id, id) on delete cascade
);

create table capacity_holds (
  id               uuid primary key default gen_random_uuid(),
  tenant_id        uuid not null references tenants(id) on delete cascade,
  order_id         uuid not null,
  order_line_id    uuid,
  pool_id          uuid not null,
  quantity         integer not null check (quantity > 0),
  starts_at        timestamptz,
  ends_at          timestamptz,
  state            text not null default 'held'
    check (state in ('held','committed','released','expired')),
  expires_at       timestamptz,
  idempotency_key  text not null,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (tenant_id, idempotency_key),
  foreign key (tenant_id, order_id) references orders (tenant_id, id) on delete cascade,
  foreign key (tenant_id, order_line_id) references order_lines (tenant_id, id) on delete cascade,
  foreign key (tenant_id, pool_id) references capacity_pools (tenant_id, id) on delete cascade
);
create index capacity_holds_pool_state_idx
  on capacity_holds (tenant_id, pool_id, state, starts_at, ends_at);
create index capacity_holds_order_idx on capacity_holds (tenant_id, order_id);

create table capacity_adjustments (
  id          uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references tenants(id) on delete cascade,
  pool_id     uuid not null,
  delta       integer not null,
  reason      text not null
    check (reason in ('restock','sale','return','correction','owner_override')),
  order_id    uuid,
  actor       text not null default 'owner'
    check (actor in ('owner','system','agent')),
  note        text not null default '',
  created_at  timestamptz not null default now(),
  foreign key (tenant_id, pool_id) references capacity_pools (tenant_id, id) on delete cascade
);
create index capacity_adjustments_pool_idx on capacity_adjustments (tenant_id, pool_id, created_at);

-- Shape A everywhere: owner writes, customer reads (the storefront and chat
-- quote availability), staff has no surface here, platform admin reads.
alter table capacity_pools enable row level security;
alter table capacity_pools force row level security;
create policy tenant_isolation on capacity_pools for all
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'))
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy platform_admin_read on capacity_pools for select using (app_is_platform_admin());
create trigger capacity_pools_touch before update on capacity_pools
  for each row execute function touch_updated_at();
grant select, insert, update, delete on capacity_pools to wren_app;

alter table offering_capacity_requirements enable row level security;
alter table offering_capacity_requirements force row level security;
create policy tenant_isolation on offering_capacity_requirements for all
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'))
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy platform_admin_read on offering_capacity_requirements for select
  using (app_is_platform_admin());
grant select, insert, update, delete on offering_capacity_requirements to wren_app;

alter table capacity_holds enable row level security;
alter table capacity_holds force row level security;
create policy tenant_isolation on capacity_holds for all
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'))
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy platform_admin_read on capacity_holds for select using (app_is_platform_admin());
create trigger capacity_holds_touch before update on capacity_holds
  for each row execute function touch_updated_at();
grant select, insert, update, delete on capacity_holds to wren_app;

-- Adjustments are the money-adjacent stock ledger: owner only, no customer and
-- no staff surface at all.
alter table capacity_adjustments enable row level security;
alter table capacity_adjustments force row level security;
create policy tenant_isolation on capacity_adjustments for all
  using (tenant_id = app_tenant_id() and app_role() = 'tenant_admin')
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy platform_admin_read on capacity_adjustments for select
  using (app_is_platform_admin());
grant select, insert, update, delete on capacity_adjustments to wren_app;
