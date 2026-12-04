"""T-003: RLS enforcement - the leakage test (database.md sections 2.2, 2.3, 11).

Seeds two tenants (A, B) with one row in every tenant-scoped table, then proves,
as the unprivileged ``wren_app`` role:

1. a tenant_admin scoped to A sees only A's rows, everywhere;
2. no tenant context (customer, tenant_id=None) sees nothing;
3. the one sanctioned RLS bypass - resolve_tenant_slug - never exposes more than
   its four documented columns, for either tenant's slug;
4. ``tenant_context`` refuses an unrecognized role;
5. a cross-tenant write (inserting a B-tenanted row while scoped to A) is rejected
   by the ``tenant_isolation`` policy's ``with check``, not merely filtered on read.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import asyncpg
import pytest
import pytest_asyncio

from app.shared import db
from tests.conftest import _app_dsn_for

pytestmark = pytest.mark.db


@dataclass(frozen=True)
class SeedTenants:
    a_id: uuid.UUID
    a_slug: str
    b_id: uuid.UUID
    b_slug: str


async def _seed_tenant(conn: asyncpg.Connection[Any], slug: str, name: str) -> uuid.UUID:
    """Insert one row into every tenant-scoped table for a fresh tenant, respecting
    FKs (including the composite (tenant_id, id) FKs on messages/tool_calls/quotes/
    escalations - database.md section 6)."""
    tenant_id: uuid.UUID = await conn.fetchval(
        "insert into tenants (slug, name) values ($1, $2) returning id", slug, name
    )
    await conn.execute("insert into tenant_config (tenant_id) values ($1)", tenant_id)
    await conn.execute(
        "insert into users (id, tenant_id, role) values (gen_random_uuid(), $1, 'owner')",
        tenant_id,
    )
    await conn.execute(
        "insert into users (id, tenant_id, role) values (gen_random_uuid(), $1, 'staff')",
        tenant_id,
    )
    document_id: uuid.UUID = await conn.fetchval(
        """
        insert into documents (tenant_id, filename, doc_type, status)
        values ($1, 'policy.pdf', 'policy', 'ready')
        returning id
        """,
        tenant_id,
    )
    # embedding passed as a literal (not a bound param) - asyncpg has no built-in
    # pgvector codec, and NULL is an explicitly allowed value for this column.
    await conn.execute(
        """
        insert into knowledge_chunks (tenant_id, document_id, content, embedding, metadata)
        values ($1, $2, 'seed content', null, '{}')
        """,
        tenant_id,
        document_id,
    )
    conversation_id: uuid.UUID = await conn.fetchval(
        "insert into conversations (tenant_id, customer_ref) values ($1, 'seed-customer') "
        "returning id",
        tenant_id,
    )
    message_id: uuid.UUID = await conn.fetchval(
        """
        insert into messages (tenant_id, conversation_id, role, content)
        values ($1, $2, 'customer', 'hello') returning id
        """,
        tenant_id,
        conversation_id,
    )
    await conn.execute(
        """
        insert into tool_calls (tenant_id, message_id, tool_name, success)
        values ($1, $2, 'search_knowledge', true)
        """,
        tenant_id,
        message_id,
    )
    category_id: uuid.UUID = await conn.fetchval(
        "insert into offering_categories (tenant_id, name, normalized_key) "
        "values ($1, 'General', 'general') returning id",
        tenant_id,
    )
    offering_id: uuid.UUID = await conn.fetchval(
        "insert into offerings (tenant_id, name, price_cents, category, category_id) "
        "values ($1, 'Widget', 500, 'General', $2) returning id",
        tenant_id,
        category_id,
    )
    await conn.execute(
        "insert into offering_category_memberships "
        "(tenant_id, offering_id, category_id, position, is_primary) "
        "values ($1, $2, $3, 0, true)",
        tenant_id,
        offering_id,
        category_id,
    )
    await conn.execute(
        """
        insert into pricing_rules (tenant_id, code, label, unit_amount_cents)
        values ($1, 'seed-rule', 'Seed Rule', 1000)
        """,
        tenant_id,
    )
    await conn.execute(
        """
        insert into quotes (tenant_id, conversation_id, line_items,
                            subtotal_cents, tax_cents, total_cents)
        values ($1, $2, '[]', 1000, 100, 1100)
        """,
        tenant_id,
        conversation_id,
    )
    order_id: uuid.UUID = await conn.fetchval(
        """
        insert into orders (tenant_id, ref_code, kind, status, state)
        values ($1, 'R-1', 'repair', 'open', 'confirmed') returning id
        """,
        tenant_id,
    )
    await conn.execute(
        """
        insert into order_lines (
          tenant_id, order_id, name_snapshot, quantity, unit_price_cents, line_total_cents
        ) values ($1, $2, 'Widget', 1, 500, 500)
        """,
        tenant_id,
        order_id,
    )
    await conn.execute(
        "insert into payments (tenant_id, order_id, kind, amount_cents) "
        "values ($1, $2, 'full', 500)",
        tenant_id,
        order_id,
    )
    await conn.execute(
        "insert into leads (tenant_id, intent, customer_name) values ($1, 'contact', 'Seed')",
        tenant_id,
    )
    pool_id: uuid.UUID = await conn.fetchval(
        "insert into capacity_pools (tenant_id, kind, name, capacity, offering_id) "
        "values ($1, 'stock', 'Seed pool', 10, $2) returning id",
        tenant_id,
        offering_id,
    )
    await conn.execute(
        "insert into offering_capacity_requirements "
        "(tenant_id, offering_id, pool_id, quantity_per_unit) values ($1, $2, $3, 1)",
        tenant_id,
        offering_id,
        pool_id,
    )
    await conn.execute(
        "insert into capacity_holds "
        "(tenant_id, order_id, pool_id, quantity, idempotency_key) "
        "values ($1, $2, $3, 1, 'seed-hold')",
        tenant_id,
        order_id,
        pool_id,
    )
    await conn.execute(
        "insert into capacity_adjustments (tenant_id, pool_id, delta, reason) "
        "values ($1, $2, 1, 'restock')",
        tenant_id,
        pool_id,
    )
    await conn.execute(
        """
        insert into availability_rules
          (tenant_id, pool_id, weekday, starts_at, ends_at, timezone)
        values ($1, $2, 0, '09:00', '17:00', 'Australia/Sydney')
        """,
        tenant_id,
        pool_id,
    )
    await conn.execute(
        """
        insert into availability_exceptions
          (tenant_id, pool_id, starts_at, ends_at, kind, note)
        values ($1, $2, now() + interval '1 day', now() + interval '1 day 1 hour',
                'blocked', 'seed')
        """,
        tenant_id,
        pool_id,
    )
    await conn.execute(
        "insert into escalations (tenant_id, conversation_id, reason) values ($1, $2, 'seed')",
        tenant_id,
        conversation_id,
    )
    await conn.execute(
        "insert into eval_runs (tenant_id, run_type, metrics) values ($1, 'retrieval', '{}')",
        tenant_id,
    )
    await conn.execute(
        "insert into cost_logs (tenant_id, conversation_id, model) values ($1, $2, 'gpt-4o-mini')",
        tenant_id,
        conversation_id,
    )
    await conn.execute(
        "insert into tenant_assets (tenant_id, kind, mime, bytes) "
        "values ($1, 'cover', 'image/jpeg', $2)",
        tenant_id,
        b"seed-bytes",
    )
    await conn.execute(
        "insert into tenant_media (tenant_id, role, type, provider, url, public_id) "
        "values ($1, 'cover', 'image', 'cloudinary', "
        "'https://example.test/cover.jpg', 'seed-cover')",
        tenant_id,
    )
    return tenant_id


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def seeded_tenants(migrated_db: str) -> SeedTenants:
    """Seed tenants A/B once for the whole session, on migrated_db's session loop.

    All awaiting happens before this returns (nothing awaited afterwards), the same
    discipline conftest.py's ``migrated_db`` follows, so the plain data returned
    (ids/slugs) is safe to reuse from tests running on their own per-function loops.
    """
    conn = await asyncpg.connect(migrated_db)
    try:
        a_slug, b_slug = "t003-rls-tenant-a", "t003-rls-tenant-b"
        a_id = await _seed_tenant(conn, a_slug, "RLS Tenant A")
        b_id = await _seed_tenant(conn, b_slug, "RLS Tenant B")
    finally:
        await conn.close()
    return SeedTenants(a_id=a_id, a_slug=a_slug, b_id=b_id, b_slug=b_slug)


@pytest_asyncio.fixture
async def app_pool(migrated_db: str) -> AsyncIterator[db.AppPool]:
    """A wren_app pool against wren_test, fresh per test (own event loop, own pool)."""
    pool = await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=4)
    try:
        yield pool
    finally:
        await db.close_pool()


async def _tenant_scoped_tables(conn: asyncpg.Connection[Any]) -> list[tuple[str, str]]:
    """(table_name, tenant-identifier column) for every tenant-scoped table.

    Derived from information_schema rather than hardcoded, so a table added later
    is automatically covered. ``tenants`` is special-cased: it carries no tenant_id
    column, its own ``id`` *is* the tenant identifier (database.md section 3).
    """
    rows = await conn.fetch(
        """
        select table_name from information_schema.columns
         where table_schema = 'public' and column_name = 'tenant_id'
         order by table_name
        """
    )
    tables = [(str(r["table_name"]), "tenant_id") for r in rows]
    tables.append(("tenants", "id"))
    return tables


async def test_tenant_admin_sees_only_own_tenant_everywhere(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    tables = await _tenant_scoped_tables(superuser_conn)
    assert len(tables) == 28, f"expected 28 tenant-scoped tables, found {len(tables)}: {tables}"

    async with db.tenant_context(seeded_tenants.a_id, "tenant_admin", pool=app_pool) as conn:
        for table, id_col in tables:
            rows = await conn.fetch(f"select {id_col} from {table}")
            ids = {r[id_col] for r in rows}
            assert ids, f"{table}: expected tenant A's seeded row to be visible"
            assert ids == {seeded_tenants.a_id}, f"{table}: leaked non-A rows: {ids}"


async def test_no_tenant_context_returns_zero_rows_everywhere(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,  # ensure data exists to *not* see
) -> None:
    tables = await _tenant_scoped_tables(superuser_conn)
    async with db.tenant_context(None, "customer", pool=app_pool) as conn:
        for table, id_col in tables:
            rows = await conn.fetch(f"select {id_col} from {table}")
            assert rows == [], f"{table}: expected zero rows with no tenant context, got {rows}"


async def test_resolver_exposes_only_the_four_public_columns(
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """Fishing through the one sanctioned RLS bypass, with no tenant context at all."""
    async with app_pool.acquire() as conn:
        for slug, tenant_id in (
            (seeded_tenants.a_slug, seeded_tenants.a_id),
            (seeded_tenants.b_slug, seeded_tenants.b_id),
        ):
            row = await conn.fetchrow("select * from resolve_tenant_slug($1)", slug)
            assert row is not None
            assert set(row.keys()) == {"id", "name", "status", "brand"}, (
                f"resolver leaked columns beyond the public four for slug {slug!r}: "
                f"{set(row.keys())}"
            )
            assert row["id"] == tenant_id


async def test_tenant_context_rejects_invalid_role(
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    with pytest.raises(ValueError, match="invalid role"):
        async with db.tenant_context(seeded_tenants.a_id, "superuser", pool=app_pool):
            pass


async def test_cross_tenant_insert_is_rejected_by_rls(
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """Write isolation: RLS's with-check, not just the read-side filter."""
    with pytest.raises(asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"):
        async with db.tenant_context(seeded_tenants.a_id, "tenant_admin", pool=app_pool) as conn:
            await conn.execute(
                "insert into offerings (tenant_id, name) values ($1, 'leaked-in')",
                seeded_tenants.b_id,
            )


async def test_role_branch_guards_order_line_and_lead_writes(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """0039's role branch: customers may capture a lead but never write money
    lines; staff read both and write neither; the owner writes both."""
    order_id = await superuser_conn.fetchval(
        "select id from orders where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    offering_id = await superuser_conn.fetchval(
        "select id from offerings where tenant_id = $1 limit 1", seeded_tenants.a_id
    )

    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        await conn.execute(
            "insert into leads (tenant_id, intent, source, customer_name) "
            "values ($1, 'quote', 'chat', 'Customer lead')",
            seeded_tenants.a_id,
        )
    # Each rejected statement runs in its own transaction: a row-level security
    # failure aborts the current transaction.
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "insert into order_lines "
                "(tenant_id, order_id, offering_id, name_snapshot, quantity, "
                "unit_price_cents, line_total_cents) "
                "values ($1, $2, $3, 'Customer line', 1, 100, 100)",
                seeded_tenants.a_id,
                order_id,
                offering_id,
            )
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "update order_lines set notes = 'customer edit' where tenant_id = $1",
                seeded_tenants.a_id,
            )

    async with db.tenant_context(seeded_tenants.a_id, "staff", pool=app_pool) as conn:
        assert (
            await conn.fetchval(
                "select count(*) from order_lines where tenant_id = $1", seeded_tenants.a_id
            )
            > 0
        )
        assert (
            await conn.fetchval(
                "select count(*) from leads where tenant_id = $1", seeded_tenants.a_id
            )
            > 0
        )
    async with db.tenant_context(seeded_tenants.a_id, "staff", pool=app_pool) as conn:
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "insert into leads (tenant_id, intent, customer_name) "
                "values ($1, 'contact', 'Staff lead')",
                seeded_tenants.a_id,
            )

    async with db.tenant_context(seeded_tenants.a_id, "tenant_admin", pool=app_pool) as conn:
        await conn.execute(
            "insert into order_lines "
            "(tenant_id, order_id, offering_id, name_snapshot, quantity, "
            "unit_price_cents, line_total_cents) "
            "values ($1, $2, $3, 'Owner line', 1, 100, 100)",
            seeded_tenants.a_id,
            order_id,
            offering_id,
        )
        await conn.execute(
            "insert into leads (tenant_id, intent, customer_name) "
            "values ($1, 'contact', 'Owner lead')",
            seeded_tenants.a_id,
        )


async def test_payments_are_customer_read_owner_write(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """0042: the public pay page reads as a customer; only the owner writes.

    The ledger has select/insert/update policies but no delete policy. A
    customer insert fails the with-check; a customer update or delete matches
    zero rows because no policy admits the write.
    """
    payment_id = await superuser_conn.fetchval(
        "select id from payments where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    order_id = await superuser_conn.fetchval(
        "select id from orders where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        assert (
            await conn.fetchval(
                "select count(*) from payments where tenant_id = $1",
                seeded_tenants.a_id,
            )
            > 0
        )
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        deleted = await conn.fetchval(
            "delete from payments where tenant_id = $1 and id = $2 returning id",
            seeded_tenants.a_id,
            payment_id,
        )
        assert deleted is None
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "insert into payments (tenant_id, order_id, kind, amount_cents) "
                "values ($1, $2, 'full', 100)",
                seeded_tenants.a_id,
                order_id,
            )
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        updated = await conn.fetchval(
            "update payments set state = 'paid' where tenant_id = $1 and id = $2 returning id",
            seeded_tenants.a_id,
            payment_id,
        )
        assert updated is None
    async with db.tenant_context(seeded_tenants.a_id, "tenant_admin", pool=app_pool) as conn:
        inserted = await conn.fetchval(
            "insert into payments (tenant_id, order_id, kind, amount_cents) "
            "values ($1, $2, 'full', 100) returning id",
            seeded_tenants.a_id,
            order_id,
        )
        assert inserted is not None
        updated = await conn.fetchval(
            "update payments set state = 'paid' where tenant_id = $1 and id = $2 returning id",
            seeded_tenants.a_id,
            payment_id,
        )
        assert updated is not None


async def test_capacity_is_owner_write_customer_read(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """0040: customers read pools and holds (storefront, chat) but no capacity
    write; adjustments are owner-only. Staff sees none (asserted by the table
    walk above, since the capacity tables are not in _STAFF_TABLES)."""
    pool_id = await superuser_conn.fetchval(
        "select id from capacity_pools where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    order_id = await superuser_conn.fetchval(
        "select id from orders where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        assert (
            await conn.fetchval(
                "select count(*) from capacity_pools where tenant_id = $1",
                seeded_tenants.a_id,
            )
            > 0
        )
        assert (
            await conn.fetchval(
                "select count(*) from capacity_holds where tenant_id = $1",
                seeded_tenants.a_id,
            )
            > 0
        )
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "insert into capacity_adjustments (tenant_id, pool_id, delta, reason) "
                "values ($1, $2, 1, 'restock')",
                seeded_tenants.a_id,
                pool_id,
            )
    async with db.tenant_context(seeded_tenants.a_id, "customer", pool=app_pool) as conn:
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "insert into capacity_holds "
                "(tenant_id, order_id, pool_id, quantity, idempotency_key) "
                "values ($1, $2, $3, 1, 'customer-hold')",
                seeded_tenants.a_id,
                order_id,
                pool_id,
            )
    async with db.tenant_context(seeded_tenants.a_id, "tenant_admin", pool=app_pool) as conn:
        await conn.execute(
            "insert into capacity_adjustments (tenant_id, pool_id, delta, reason) "
            "values ($1, $2, 1, 'restock')",
            seeded_tenants.a_id,
            pool_id,
        )
        await conn.execute(
            "insert into capacity_holds "
            "(tenant_id, order_id, pool_id, quantity, idempotency_key) "
            "values ($1, $2, $3, 1, 'owner-hold')",
            seeded_tenants.a_id,
            order_id,
            pool_id,
        )


_STAFF_TABLES = {
    "conversations",
    "messages",
    "tool_calls",
    "escalations",
    "quotes",
    "orders",
    "order_lines",
    "leads",
    "cost_logs",
    "eval_runs",
}


async def test_staff_sees_only_the_conversation_tables(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """The 0025 role branch: a staff member reads exactly the conversation
    tables (the C-6 work surface) and nothing on the admin tables."""
    async with db.tenant_context(seeded_tenants.a_id, "staff", pool=app_pool) as conn:
        for table, id_col in await _tenant_scoped_tables(superuser_conn):
            rows = await conn.fetch(f"select {id_col} from {table}")
            ids = {r[id_col] for r in rows}
            if table in _STAFF_TABLES:
                assert ids == {seeded_tenants.a_id}, f"{table}: staff should see A's rows"
            else:
                assert not ids, f"{table}: staff must see no rows, got {ids}"


async def test_staff_can_insert_only_its_conversation_messages(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """Staff's message write surface is exactly human_agent replies and the
    takeover stamp - a customer-message insert must fail the with-check."""
    conversation_id = await superuser_conn.fetchval(
        "select id from conversations where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    async with db.tenant_context(seeded_tenants.a_id, "staff", pool=app_pool) as conn:
        await conn.execute(
            "insert into messages (tenant_id, conversation_id, role, content) "
            "values ($1, $2, 'human_agent', 'on it')",
            seeded_tenants.a_id,
            conversation_id,
        )
        await conn.execute(
            "insert into messages (tenant_id, conversation_id, role, content) "
            "values ($1, $2, 'system', 'You took over this conversation')",
            seeded_tenants.a_id,
            conversation_id,
        )
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "insert into messages (tenant_id, conversation_id, role, content) "
                "values ($1, $2, 'customer', 'hello')",
                seeded_tenants.a_id,
                conversation_id,
            )


async def test_staff_takeover_only_flips_human_and_open(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """C-6's takeover endpoints move a conversation open <-> human; any other
    status change (escalated, closed) is owner-only."""
    conversation_id = await superuser_conn.fetchval(
        "select id from conversations where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    async with db.tenant_context(seeded_tenants.a_id, "staff", pool=app_pool) as conn:
        updated = await conn.fetchval(
            "update conversations set status = 'human' "
            "where tenant_id = $1 and id = $2 and status = 'open' returning id",
            seeded_tenants.a_id,
            conversation_id,
        )
        assert updated is not None
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "update conversations set status = 'escalated' where tenant_id = $1 and id = $2",
                seeded_tenants.a_id,
                conversation_id,
            )


async def test_staff_claims_and_resolves_escalations(
    superuser_conn: asyncpg.Connection[Any],
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """The escalations queue is staff's core surface: claim, then resolve."""
    escalation_id = await superuser_conn.fetchval(
        "select id from escalations where tenant_id = $1 limit 1", seeded_tenants.a_id
    )
    async with db.tenant_context(seeded_tenants.a_id, "staff", pool=app_pool) as conn:
        claimed = await conn.fetchval(
            "update escalations set status = 'claimed' "
            "where tenant_id = $1 and id = $2 and status = 'open' returning id",
            seeded_tenants.a_id,
            escalation_id,
        )
        assert claimed is not None
        resolved = await conn.fetchval(
            "update escalations set status = 'resolved' "
            "where tenant_id = $1 and id = $2 and status = 'claimed' returning id",
            seeded_tenants.a_id,
            escalation_id,
        )
        assert resolved is not None


async def test_staff_cannot_write_or_delete_admin_rows(
    app_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """No staff policy grants INSERT on admin tables (with-check fails) or
    DELETE anywhere (zero rows match - the policies silently filter)."""
    async with db.tenant_context(seeded_tenants.a_id, "staff", pool=app_pool) as conn:
        # DELETE matches zero rows (no staff policy grants it) - a silent
        # filter, so it must run before the INSERT, whose with-check failure
        # aborts the transaction.
        deleted = await conn.fetchval(
            "delete from conversations where tenant_id = $1 returning id", seeded_tenants.a_id
        )
        assert deleted is None
        with pytest.raises(
            asyncpg.exceptions.InsufficientPrivilegeError, match="row-level security"
        ):
            await conn.execute(
                "insert into offerings (tenant_id, name) values ($1, 'Nope')",
                seeded_tenants.a_id,
            )


@pytest_asyncio.fixture
async def single_conn_pool(migrated_db: str) -> AsyncIterator[db.AppPool]:
    """A max_size=1 wren_app pool: every acquire returns the same physical connection,
    which is exactly what the pool-reuse leak tests need."""
    pool = await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=1)
    try:
        yield pool
    finally:
        await db.close_pool()


async def _assert_connection_carries_no_tenant_context(
    pool: db.AppPool, expected_pid: int, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tables = await _tenant_scoped_tables(superuser_conn)
    async with pool.acquire() as conn:
        pid: int = await conn.fetchval("select pg_backend_pid()")
        assert pid == expected_pid, "expected the same physical connection to be reused"
        tenant_setting = await conn.fetchval("select current_setting('app.tenant_id', true)")
        role_setting = await conn.fetchval("select current_setting('app.role', true)")
        assert tenant_setting in (None, ""), (
            f"app.tenant_id leaked across release: {tenant_setting}"
        )
        assert role_setting in (None, ""), f"app.role leaked across release: {role_setting}"
        for table, id_col in tables:
            rows = await conn.fetch(f"select {id_col} from {table}")
            assert rows == [], f"{table}: rows visible on a released connection: {rows}"


async def test_tenant_context_does_not_leak_across_pool_reuse_after_commit(
    superuser_conn: asyncpg.Connection[Any],
    single_conn_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    """The primary threat model: a pooled connection previously scoped to tenant A must
    carry nothing over when reused. Would catch set_config(..., false) or the settings
    being applied outside the transaction."""
    async with db.tenant_context(seeded_tenants.a_id, "tenant_admin", pool=single_conn_pool) as c:
        pid: int = await c.fetchval("select pg_backend_pid()")
        assert await c.fetchval("select count(*) from offerings") == 1  # context works
    await _assert_connection_carries_no_tenant_context(single_conn_pool, pid, superuser_conn)


async def test_tenant_context_does_not_leak_across_pool_reuse_after_rollback(
    superuser_conn: asyncpg.Connection[Any],
    single_conn_pool: db.AppPool,
    seeded_tenants: SeedTenants,
) -> None:
    pid = 0
    with pytest.raises(RuntimeError, match="boom"):
        async with db.tenant_context(
            seeded_tenants.a_id, "tenant_admin", pool=single_conn_pool
        ) as c:
            pid = await c.fetchval("select pg_backend_pid()")
            raise RuntimeError("boom")
    await _assert_connection_carries_no_tenant_context(single_conn_pool, pid, superuser_conn)
