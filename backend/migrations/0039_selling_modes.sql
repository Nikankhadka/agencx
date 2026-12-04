-- 0039_selling_modes.sql - ticket 32 slice B: the order kernel, order lines,
-- leads, the offering ordering axes, and the extended quote lifecycle.
-- One work object: a booking, quote, or order is a row in orders; lines carry
-- the engine-computed amounts.

-- Orders extension. status stays the tenant-facing display label; state is the
-- canonical machine the service owns.
alter table orders
  add column state text not null default 'draft'
    check (state in ('draft','quoted','pending_owner','confirmed','in_progress',
                     'ready','fulfilled','completed','cancelled','declined',
                     'expired','no_show')),
  add column conversation_id uuid,
  add column lead_id uuid,
  add column quote_id uuid,
  add column fulfillment_mode text
    check (fulfillment_mode is null or fulfillment_mode in
           ('in_house','pickup','delivery','onsite','remote','digital','shipping')),
  add column time_mode text
    check (time_mode is null or time_mode in ('none','asap','slot','window','scheduled')),
  add column promise_at timestamptz,
  add column starts_at timestamptz,
  add column ends_at timestamptz,
  add column timezone text,
  add column acceptance_mode text not null default 'auto'
    check (acceptance_mode in ('auto','owner','deposit')),
  add column total_cents integer check (total_cents is null or total_cents >= 0),
  add column payment_state text not null default 'unpaid'
    check (payment_state in ('unpaid','deposit_due','deposit_paid','paid',
                             'refunded','partially_refunded','failed')),
  add column accepted_at timestamptz,
  add column confirmed_at timestamptz,
  add column completed_at timestamptz,
  add column cancelled_at timestamptz;

alter table orders add constraint orders_tenant_id_id_key unique (tenant_id, id);
create index orders_tenant_state_idx on orders (tenant_id, state, created_at desc);
create index orders_tenant_time_idx on orders (tenant_id, starts_at, ends_at);
create index orders_tenant_conversation_idx on orders (tenant_id, conversation_id);

-- Legacy mock rows predate state. Match the seeds' status vocabulary so a
-- closed/completed/fulfilled row is not left sitting in the draft column.
update orders
set state = case
  when status in ('closed','completed','fulfilled') then 'completed'
  else 'confirmed'
end;

-- Order lines. Amounts are written only by the pricing engine (or copied from
-- an offering's fixed price); no request body carries them.
create table order_lines (
  id                uuid primary key default gen_random_uuid(),
  tenant_id         uuid not null references tenants(id) on delete cascade,
  order_id          uuid not null,
  offering_id       uuid,
  name_snapshot     text not null,
  quantity          integer not null check (quantity > 0),
  unit_price_cents  integer not null check (unit_price_cents >= 0),
  line_total_cents  integer not null check (line_total_cents >= 0),
  line_state        text not null default 'pending'
    check (line_state in ('pending','ready','fulfilled','cancelled','substituted')),
  modifiers         jsonb not null default '{}',
  notes             text not null default '',
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  unique (tenant_id, id),
  foreign key (tenant_id, order_id) references orders (tenant_id, id) on delete cascade,
  -- PostgreSQL 15+ lets `set null` name only the referencing column; a plain
  -- composite set null would also try to null the NOT NULL tenant_id (the same
  -- trap noted in 0034).
  foreign key (tenant_id, offering_id) references offerings (tenant_id, id)
    on delete set null (offering_id)
);
create index order_lines_order_idx on order_lines (tenant_id, order_id);

alter table order_lines enable row level security;
alter table order_lines force row level security;
create policy tenant_isolation on order_lines for all
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'))
  with check (tenant_id = app_tenant_id() and app_role() = 'tenant_admin');
create policy staff_read on order_lines for select
  using (tenant_id = app_tenant_id() and app_role() = 'staff');
create policy platform_admin_read on order_lines for select using (app_is_platform_admin());
create trigger order_lines_touch before update on order_lines
  for each row execute function touch_updated_at();
grant select, insert, update, delete on order_lines to wren_app;

-- Leads are channel-agnostic: chat, form, phone, walk-in, and social all write
-- the same row. No vertical appears in source.
create table leads (
  id               uuid primary key default gen_random_uuid(),
  tenant_id        uuid not null references tenants(id) on delete cascade,
  conversation_id  uuid,
  source           text not null default 'chat'
    check (source in ('chat','form','phone','walk_in','social','other')),
  intent           text not null check (intent in ('order','booking','quote','contact')),
  customer_name    text,
  customer_email   text,
  customer_phone   text,
  offering_id      uuid,
  preferred_start  timestamptz,
  preferred_end    timestamptz,
  notes            text not null default '',
  status           text not null default 'new'
    check (status in ('new','contacted','quoted','won','lost','expired')),
  order_id         uuid,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (tenant_id, id),
  foreign key (tenant_id, offering_id) references offerings (tenant_id, id)
    on delete set null (offering_id)
);
create index leads_tenant_status_idx on leads (tenant_id, status, created_at desc);

alter table leads enable row level security;
alter table leads force row level security;
create policy tenant_isolation on leads for all
  using (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'))
  with check (tenant_id = app_tenant_id() and app_role() in ('tenant_admin', 'customer'));
create policy staff_read on leads for select
  using (tenant_id = app_tenant_id() and app_role() = 'staff');
create policy platform_admin_read on leads for select using (app_is_platform_admin());
create trigger leads_touch before update on leads
  for each row execute function touch_updated_at();
grant select, insert, update, delete on leads to wren_app;

-- Offering ordering axes: the six capabilities the owner edits, plus the
-- per-offering timing and acceptance fields the kernels read.
alter table offerings
  add column purchase_mode text not null default 'instant'
    check (purchase_mode in ('instant','quote')),
  add column fulfillment_modes jsonb not null default '["in_house"]',
  add column time_mode text not null default 'none'
    check (time_mode in ('none','asap','slot','window','scheduled')),
  add column duration_minutes integer check (duration_minutes is null or duration_minutes > 0),
  add column buffer_before_minutes integer not null default 0 check (buffer_before_minutes >= 0),
  add column buffer_after_minutes integer not null default 0 check (buffer_after_minutes >= 0),
  add column capacity_per_slot integer not null default 1 check (capacity_per_slot > 0),
  add column stock_mode text not null default 'none'
    check (stock_mode in ('none','flag','counted')),
  add column sold_out boolean not null default false,
  add column acceptance_mode text not null default 'auto'
    check (acceptance_mode in ('auto','owner','deposit')),
  add column deposit_bps integer not null default 0 check (deposit_bps between 0 and 10000),
  add column lead_time_minutes integer not null default 0 check (lead_time_minutes >= 0);

-- Quotes extension: accepted/declined join the lifecycle, a quote can point at
-- its order/lead, and the customer-facing reference is stored beside orders'.
alter table quotes
  add column order_id uuid,
  add column lead_id uuid,
  add column source text not null default 'instant'
    check (source in ('instant','owner')),
  add column accepted_at timestamptz,
  add column declined_at timestamptz,
  add column ref_code text;

alter table quotes drop constraint if exists quotes_status_check;
alter table quotes add constraint quotes_status_check
  check (status in ('draft','sent','accepted','declined','expired'));
alter table quotes add constraint quotes_tenant_id_id_key unique (tenant_id, id);
-- Nullable so legacy rows stay valid; Postgres unique allows multiple nulls.
alter table quotes add constraint quotes_tenant_id_ref_code_key unique (tenant_id, ref_code);

-- The immutability trigger keeps amounts, identity, and the conversation
-- frozen; only the status machine and its accept/decline stamps move.
create or replace function quotes_immutable() returns trigger language plpgsql as
$$
begin
  if new.line_items      is distinct from old.line_items
  or new.subtotal_cents  is distinct from old.subtotal_cents
  or new.tax_cents       is distinct from old.tax_cents
  or new.total_cents     is distinct from old.total_cents
  or new.tenant_id       is distinct from old.tenant_id
  or new.conversation_id is distinct from old.conversation_id
  or new.id              is distinct from old.id
  or new.created_at      is distinct from old.created_at
  or new.order_id        is distinct from old.order_id
  or new.lead_id         is distinct from old.lead_id
  or new.source          is distinct from old.source
  or new.ref_code        is distinct from old.ref_code then
    raise exception 'quotes are immutable except status';
  end if;
  if not ((old.status, new.status) in (
      ('draft','sent'),
      ('draft','expired'),
      ('sent','accepted'),
      ('sent','declined'),
      ('sent','expired'),
      ('accepted','expired'),
      (old.status, old.status)
  )) then
    raise exception 'invalid quote status transition % -> %', old.status, new.status;
  end if;
  return new;
end
$$;
