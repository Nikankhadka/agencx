"""T-002: the migration runner applies 0001-0008 to a fresh database, idempotently."""

from __future__ import annotations

from typing import Any

import asyncpg
import pytest

from app.shared.migrate import MIGRATIONS_DIR, run_migrations

pytestmark = pytest.mark.db

EXPECTED_TABLES = {
    "tenants",
    "tenant_config",
    "users",
    "platform_admins",
    "documents",
    "knowledge_chunks",
    "conversations",
    "messages",
    "tool_calls",
    "offerings",
    "pricing_rules",
    "quotes",
    "orders",
    "order_lines",
    "payments",
    "leads",
    "escalations",
    "eval_runs",
    "cost_logs",
    "tenant_assets",
    "tenant_media",
    "offering_categories",
    "offering_category_memberships",
    "capacity_pools",
    "offering_capacity_requirements",
    "capacity_holds",
    "capacity_adjustments",
    "availability_rules",
    "availability_exceptions",
}


async def test_all_migrations_recorded(superuser_conn: asyncpg.Connection[Any]) -> None:
    on_disk = sorted(p.name for p in MIGRATIONS_DIR.glob("*.sql"))
    # 0001-0008 per phase 1 (T-002); 0009 adds T-004's auth pre-context
    # resolvers; 0010 retargets embeddings to the 384-dim provider-agnostic
    # contract; 0011 adds T-020's escalation dedupe index; 0012 adds T-021's
    # messages.metadata column; 0013 adds T-033's platform_admin write access
    # on tenant_config; 0014 adds T-052's onboarding business fields; 0015 adds
    # T-056's 'website' document type for URL ingestion; 0016 is D-2's
    # enabled_tools lean default, reserved when it was written and landed after
    # 0020 - the runner applies by filename and skips what is already applied,
    # so arriving out of sequence is fine and it depends on nothing after 0003;
    # 0017 adds O-2's login-in-chat auth_codes table; 0018 adds P-4's documents
    # .updated_at + touch trigger, the knowledge_version derivation; 0019 adds
    # O-3's draft status + documents.structured, the reviewable knowledge record;
    # 0020 adds C-6's 'human' conversation status + escalations.summary, the
    # takeover state and the owner's one-line note; 0021 adds E-6's
    # tenant_assets, the Booking page's cover photo; 0022 drops auth_codes -
    # login-in-chat moved to GoTrue OTP, which owns code issuance now; 0023
    # renames catalog_items to offerings (D24/M-1), 0006 keeping its original
    # CREATE TABLE because migrations are append-only; 0024 adds M-4's
    # offerings.position, the order the owner puts their storefront list in;
    # 0025 (F-3) drops tenant_config.escalation_threshold, offerings.attributes
    # and the write-only eval_cases table, adds app_role() plus the staff
    # role-branched RLS policies, and carries the M-2 media tables
    # (offerings.category, tenant_media) in the same file; 0026 adds W-6's
    # documents.offerings, the candidates extracted once at ingest instead of
    # re-derived on every read; 0027 back-fills W-9's config->customer_voice from
    # the free-text tone column, which application code stops reading with that
    # ticket - the columns themselves are dropped by a later ticket, not this one;
    # 0028 adds W-11's documents.failure_stage/failure_retryable/failed_at, so a
    # processing failure that used to vanish into a 422 is now a retryable row;
    # 0029 (W-10) drops the retired tenant_config.system_prompt and .tone
    # columns, once W-9's reader removal and 0027's customer_voice backfill were
    # verified in production; 0030 keeps that failure metadata off non-failed
    # rows without requiring a legacy failed row to be backfilled; 0031 adds the
    # tenant-scoped offering_categories table and offerings.category_id, so a
    # category is a row the owner can rename once rather than a label repeated on
    # every offering; 0032 adds the escalation's intent family; 0033 adds
    # conversations.customer_email, the escalation-scoped contact column; 0034
    # adds multi-category offering memberships while retaining the 0031 primary
    # category columns as a compatibility projection; 0035 adds RF-18's
    # conversations.owner_read_at, the owner's read marker for the chat queue;
    # 0036 adds RF-4's offerings.pricing_wording, the display-only alternative
    # to a fixed price; 0037 adds RF-10's conversations.opening_name_asks, the
    # persisted opening-phase preferred-name ask counter; 0038 adds D44's
    # conversations.resolved_at, the conversation-level resolution marker; 0039
    # adds ticket 32 slice B's order state/lines, leads, offering ordering axes,
    # and the quotes lifecycle extension; 0040 adds ticket 32 slice C's capacity
    # pools, offering requirements, holds, and stock adjustments; 0041 adds
    # ticket 32 slice D's weekly availability rules and absolute exceptions;
    # 0042 adds ticket 32 slice E's payments ledger.
    assert len(on_disk) == 42, "expected migrations 0001-0042"
    applied = await superuser_conn.fetch("select version from schema_migrations order by version")
    assert [r["version"] for r in applied] == on_disk


async def test_rerun_is_idempotent(migrated_db: str) -> None:
    assert await run_migrations(migrated_db) == []


async def test_failure_metadata_is_rejected_on_non_failed_documents(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    tenant_id = await superuser_conn.fetchval(
        "insert into tenants (slug, name) values ('t002-failure-check', 'Failure Check') "
        "returning id"
    )
    document_id = await superuser_conn.fetchval(
        "insert into documents (tenant_id, filename, doc_type, status) "
        "values ($1, 'notes.txt', 'other', 'ready') returning id",
        tenant_id,
    )
    with pytest.raises(asyncpg.CheckViolationError):
        await superuser_conn.execute(
            "update documents set failure_stage = 'embed' where id = $1", document_id
        )
    # Legacy failed rows with no metadata remain valid and do not need a risky
    # backfill merely to apply this constraint.
    await superuser_conn.execute(
        "update documents set status = 'failed' where id = $1", document_id
    )
    await superuser_conn.execute("delete from tenants where id = $1", tenant_id)


async def test_every_designed_table_exists(superuser_conn: asyncpg.Connection[Any]) -> None:
    rows = await superuser_conn.fetch("select tablename from pg_tables where schemaname = 'public'")
    tables = {r["tablename"] for r in rows}
    missing = EXPECTED_TABLES - tables
    assert not missing, f"tables missing from migrations: {missing}"


async def test_offering_memberships_enforce_tenant_primary_and_cascades(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    first_tenant = await superuser_conn.fetchval(
        "insert into tenants (slug, name) values ('membership-a', 'Membership A') returning id"
    )
    second_tenant = await superuser_conn.fetchval(
        "insert into tenants (slug, name) values ('membership-b', 'Membership B') returning id"
    )
    offering_id = await superuser_conn.fetchval(
        "insert into offerings (tenant_id, name) values ($1, 'Repair') returning id",
        first_tenant,
    )
    first_category = await superuser_conn.fetchval(
        "insert into offering_categories (tenant_id, name, normalized_key) "
        "values ($1, 'Repairs', 'repairs') returning id",
        first_tenant,
    )
    second_category = await superuser_conn.fetchval(
        "insert into offering_categories (tenant_id, name, normalized_key) "
        "values ($1, 'Screen care', 'screen care') returning id",
        first_tenant,
    )
    foreign_category = await superuser_conn.fetchval(
        "insert into offering_categories (tenant_id, name, normalized_key) "
        "values ($1, 'Foreign', 'foreign') returning id",
        second_tenant,
    )
    await superuser_conn.execute(
        "insert into offering_category_memberships "
        "(tenant_id, offering_id, category_id, position, is_primary) "
        "values ($1, $2, $3, 0, true)",
        first_tenant,
        offering_id,
        first_category,
    )
    with pytest.raises(asyncpg.UniqueViolationError):
        await superuser_conn.execute(
            "insert into offering_category_memberships "
            "(tenant_id, offering_id, category_id, position, is_primary) "
            "values ($1, $2, $3, 1, true)",
            first_tenant,
            offering_id,
            second_category,
        )
    with pytest.raises(asyncpg.ForeignKeyViolationError):
        await superuser_conn.execute(
            "insert into offering_category_memberships "
            "(tenant_id, offering_id, category_id, position, is_primary) "
            "values ($1, $2, $3, 1, false)",
            first_tenant,
            offering_id,
            foreign_category,
        )
    await superuser_conn.execute("delete from offerings where id=$1", offering_id)
    assert (
        await superuser_conn.fetchval(
            "select count(*) from offering_category_memberships where offering_id=$1",
            offering_id,
        )
        == 0
    )
    await superuser_conn.execute(
        "delete from tenants where id=any($1::uuid[])", [first_tenant, second_tenant]
    )


async def test_rls_enabled_and_forced_everywhere(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    rows = await superuser_conn.fetch(
        """
        select relname, relrowsecurity, relforcerowsecurity
          from pg_class
         where relkind = 'r' and relnamespace = 'public'::regnamespace
           and relname <> 'schema_migrations'
        """
    )
    bad = [r["relname"] for r in rows if not (r["relrowsecurity"] and r["relforcerowsecurity"])]
    assert not bad, f"RLS not enabled+forced on: {bad}"


async def test_wren_app_role_has_no_bypassrls(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    row = await superuser_conn.fetchrow(
        "select rolbypassrls, rolsuper, rolcanlogin from pg_roles where rolname = 'wren_app'"
    )
    assert row is not None, "wren_app role missing"
    assert not row["rolbypassrls"] and not row["rolsuper"] and row["rolcanlogin"]


async def test_resolver_role_and_function_surface(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    """Pin the single sanctioned RLS bypass: role shape, ownership, ACL, column set."""
    role = await superuser_conn.fetchrow(
        "select rolcanlogin, rolbypassrls, rolsuper from pg_roles where rolname = 'wren_resolver'"
    )
    assert role is not None, "wren_resolver role missing"
    assert not role["rolcanlogin"] and role["rolbypassrls"] and not role["rolsuper"]

    fn = await superuser_conn.fetchrow(
        """
        select p.proowner::regrole::text as owner, p.prosecdef, p.proacl::text as acl
          from pg_proc p
         where p.proname = 'resolve_tenant_slug'
        """
    )
    assert fn is not None, "resolve_tenant_slug missing"
    assert fn["owner"] == "wren_resolver"
    assert fn["prosecdef"], "resolver must be SECURITY DEFINER"
    acl = fn["acl"] or ""
    assert "wren_app=X" in acl, "wren_app must keep EXECUTE"
    assert "=X/" not in acl.replace("wren_app=X/", "").replace("wren_resolver=X/", ""), (
        f"PUBLIC must not hold EXECUTE on the resolver: {acl}"
    )

    tenant_id = await superuser_conn.fetchval(
        """
        insert into tenants (slug, name) values ('t002-resolver', 'Resolver Probe')
        on conflict (slug) do update set name = excluded.name
        returning id
        """
    )
    row = await superuser_conn.fetchrow("select * from resolve_tenant_slug('t002-resolver')")
    assert row is not None
    assert set(row.keys()) == {"id", "name", "status", "brand"}, (
        "resolver must return exactly its four public columns"
    )
    await superuser_conn.execute("delete from tenants where id = $1", tenant_id)


async def test_wren_app_cannot_delete_quotes(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    """Quotes are tamper-proof records: the app role holds no DELETE privilege."""
    can_delete = await superuser_conn.fetchval(
        "select has_table_privilege('wren_app', 'quotes', 'delete')"
    )
    assert can_delete is False


async def test_quotes_total_check_rejects_mismatch(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    """Spot-check a CHECK constraint: total_cents must equal subtotal + tax."""
    tenant_id = await superuser_conn.fetchval(
        """
        insert into tenants (slug, name) values ('t002-check', 'T002')
        on conflict (slug) do update set name = excluded.name
        returning id
        """
    )
    conv = await superuser_conn.fetchrow(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    assert conv is not None
    with pytest.raises(asyncpg.CheckViolationError):
        await superuser_conn.execute(
            """
            insert into quotes (tenant_id, conversation_id, line_items,
                                subtotal_cents, tax_cents, total_cents)
            values ($1, $2, '[]', 1000, 100, 9999)
            """,
            tenant_id,
            conv["id"],
        )
    await superuser_conn.execute("delete from tenants where id = $1", tenant_id)


async def test_escalation_intent_and_customer_email_columns(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    """Pin 0032/0033: escalation intent is nullable + family-checked; email nullable."""
    tenant_id = await superuser_conn.fetchval(
        """
        insert into tenants (slug, name) values ('t002-intent', 'T002')
        on conflict (slug) do update set name = excluded.name
        returning id
        """
    )
    # Separate conversations: the dedupe index is unique per
    # (tenant_id, conversation_id) where status = 'open'.
    first = await superuser_conn.fetchrow(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    second = await superuser_conn.fetchrow(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    third = await superuser_conn.fetchrow(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    assert first is not None and second is not None and third is not None
    # Null intent inserts fine: limit escalations and rows written before 0032.
    await superuser_conn.execute(
        "insert into escalations (tenant_id, conversation_id, reason) values ($1, $2, 'legacy')",
        tenant_id,
        first["id"],
    )
    # A valid family inserts fine.
    await superuser_conn.execute(
        """
        insert into escalations (tenant_id, conversation_id, reason, intent)
        values ($1, $2, 'human_requested', 'support')
        """,
        tenant_id,
        second["id"],
    )
    with pytest.raises(asyncpg.CheckViolationError):
        await superuser_conn.execute(
            """
            insert into escalations (tenant_id, conversation_id, reason, intent)
            values ($1, $2, 'human_requested', 'bogus')
            """,
            tenant_id,
            third["id"],
        )
    # customer_email accepts a text value and stays null by default.
    await superuser_conn.execute(
        "update conversations set customer_email = 'sam@example.com' where id = $1", first["id"]
    )
    assert (
        await superuser_conn.fetchval(
            "select customer_email from conversations where id = $1", first["id"]
        )
        == "sam@example.com"
    )
    assert (
        await superuser_conn.fetchval(
            "select customer_email from conversations where id = $1", second["id"]
        )
        is None
    )
    await superuser_conn.execute("delete from tenants where id = $1", tenant_id)


async def test_conversations_opening_name_asks_column(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    """Pin 0037: the opening-phase ask counter is an integer, not null, default 0.

    It persists on the row (not in turn state) so a same-tab refresh cannot hand
    the customer a third ask. Existing conversations backfill to 0.
    """
    column = await superuser_conn.fetchrow(
        """
        select data_type, is_nullable, column_default
          from information_schema.columns
         where table_name = 'conversations' and column_name = 'opening_name_asks'
        """
    )
    assert column is not None, "conversations.opening_name_asks missing"
    assert column["data_type"] == "integer"
    assert column["is_nullable"] == "NO"
    assert column["column_default"] == "0"
    tenant_id = await superuser_conn.fetchval(
        """
        insert into tenants (slug, name) values ('t002-name-asks', 'T002')
        on conflict (slug) do update set name = excluded.name
        returning id
        """
    )
    conversation_id = await superuser_conn.fetchval(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    # A fresh row defaults to 0, and the counter increments in place.
    assert (
        await superuser_conn.fetchval(
            "select opening_name_asks from conversations where id = $1", conversation_id
        )
        == 0
    )
    await superuser_conn.execute(
        "update conversations set opening_name_asks = opening_name_asks + 1 where id = $1",
        conversation_id,
    )
    assert (
        await superuser_conn.fetchval(
            "select opening_name_asks from conversations where id = $1", conversation_id
        )
        == 1
    )
    await superuser_conn.execute("delete from tenants where id = $1", tenant_id)


async def test_conversations_resolved_at_column(
    superuser_conn: asyncpg.Connection[Any],
) -> None:
    """Pin 0038: the resolution marker is nullable (most rows are unresolved),
    and a customer reply clears it rather than moving the ownership status."""
    column = await superuser_conn.fetchrow(
        """
        select data_type, is_nullable
          from information_schema.columns
         where table_name = 'conversations' and column_name = 'resolved_at'
        """
    )
    assert column is not None, "conversations.resolved_at missing"
    assert column["data_type"] == "timestamp with time zone"
    assert column["is_nullable"] == "YES"
    tenant_id = await superuser_conn.fetchval(
        """
        insert into tenants (slug, name) values ('t002-resolved-at', 'T002')
        on conflict (slug) do update set name = excluded.name
        returning id
        """
    )
    conversation_id = await superuser_conn.fetchval(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    assert (
        await superuser_conn.fetchval(
            "select resolved_at from conversations where id = $1", conversation_id
        )
        is None
    )
    await superuser_conn.execute(
        "update conversations set resolved_at = now() where id = $1", conversation_id
    )
    assert (
        await superuser_conn.fetchval(
            "select resolved_at from conversations where id = $1", conversation_id
        )
        is not None
    )
    await superuser_conn.execute("delete from tenants where id = $1", tenant_id)


async def test_quote_immutability_trigger(superuser_conn: asyncpg.Connection[Any]) -> None:
    tenant_id = await superuser_conn.fetchval(
        """
        insert into tenants (slug, name) values ('t002-immutable', 'T002')
        on conflict (slug) do update set name = excluded.name
        returning id
        """
    )
    conv = await superuser_conn.fetchrow(
        "insert into conversations (tenant_id) values ($1) returning id", tenant_id
    )
    assert conv is not None
    quote = await superuser_conn.fetchrow(
        """
        insert into quotes (tenant_id, conversation_id, line_items,
                            subtotal_cents, tax_cents, total_cents)
        values ($1, $2, '[]', 1000, 100, 1100) returning id
        """,
        tenant_id,
        conv["id"],
    )
    assert quote is not None
    # amounts are frozen
    with pytest.raises(asyncpg.RaiseError, match="immutable"):
        await superuser_conn.execute(
            "update quotes set subtotal_cents = 1, tax_cents = 0, total_cents = 1 where id = $1",
            quote["id"],
        )
    # legal status walk: draft -> sent -> expired
    await superuser_conn.execute("update quotes set status = 'sent' where id = $1", quote["id"])
    await superuser_conn.execute("update quotes set status = 'expired' where id = $1", quote["id"])
    # illegal transition
    with pytest.raises(asyncpg.RaiseError, match="status transition"):
        await superuser_conn.execute(
            "update quotes set status = 'draft' where id = $1", quote["id"]
        )
    await superuser_conn.execute("delete from tenants where id = $1", tenant_id)
