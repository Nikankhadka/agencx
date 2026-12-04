-- 0042_payments.sql - ticket 32 slice E: the cash, bank, and terminal ledger.
--
-- The ledger is the source of truth for money that has actually been collected
-- or refunded; ``orders.payment_state`` is a cached projection written by the
-- payments service after every ledger write. No card data is stored anywhere:
-- a ledger row records only an amount, a kind, a state, and when it settled.

create table payments (
  id            uuid primary key default gen_random_uuid(),
  tenant_id     uuid not null references tenants(id) on delete cascade,
  order_id      uuid not null,
  quote_id      uuid,
  kind          text not null check (kind in ('deposit','balance','full','refund')),
  amount_cents  integer not null check (amount_cents >= 0),
  currency      text not null default 'AUD',
  state         text not null default 'due'
    check (state in ('due','processing','paid','failed','refunded')),
  provider      text not null default 'ledger'
    check (provider in ('ledger','stripe')),
  provider_ref  text,
  paid_at       timestamptz,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  unique (tenant_id, provider, provider_ref),
  foreign key (tenant_id, order_id) references orders (tenant_id, id) on delete cascade,
  foreign key (tenant_id, quote_id) references quotes (tenant_id, id) on delete set null
);
create index payments_order_idx on payments (tenant_id, order_id, state);

-- Shape A: the customer reads the ledger for the public pay page, the owner
-- writes it, staff has no money surface, and the platform admin reads. The
-- ledger is append-only from the app's point of view: there is no delete
-- policy, and update is owner-only with a tenant check on both sides.
alter table payments enable row level security;
alter table payments force row level security;
create policy tenant_isolation on payments for select
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'));
create policy tenant_insert on payments for insert
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy tenant_update on payments for update
  using (tenant_id = app_tenant_id() and app_role() = 'tenant_admin')
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy platform_admin_read on payments for select using (app_is_platform_admin());
create trigger payments_touch before update on payments
  for each row execute function touch_updated_at();
grant select, insert, update, delete on payments to wren_app;
