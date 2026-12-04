"""Ticket 32 slice B: lead capture, status filtering, tenant isolation."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import asyncpg
import pytest
import pytest_asyncio

from app.features.leads import service
from app.shared import db
from tests.conftest import _app_dsn_for

pytestmark = pytest.mark.db


@pytest_asyncio.fixture
async def app_pool(migrated_db: str) -> AsyncIterator[None]:
    await db.create_pool(dsn=_app_dsn_for(migrated_db), min_size=1, max_size=4)
    try:
        yield
    finally:
        await db.close_pool()


async def _tenant(conn: asyncpg.Connection[Any], prefix: str) -> Any:
    return await conn.fetchval(
        "insert into tenants (slug, name) values ($1, $2) returning id",
        f"{prefix}-{uuid4().hex[:8]}",
        prefix,
    )


async def test_create_list_and_get_leads(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    tenant_id = await _tenant(superuser_conn, "leads-create")

    lead = await service.create_lead(
        tenant_id=tenant_id,
        source="phone",
        intent="quote",
        customer_name="Sam",
        customer_email="sam@example.com",
        notes="Needs a quote for Friday",
    )
    assert lead["status"] == "new"
    assert lead["source"] == "phone"
    assert lead["intent"] == "quote"

    second = await service.create_lead(
        tenant_id=tenant_id,
        source="form",
        intent="order",
        customer_name="Alex",
        customer_phone="0400000000",
        status="contacted",
    )

    all_leads = await service.list_leads(tenant_id=tenant_id)
    assert {row["id"] for row in all_leads} == {lead["id"], second["id"]}

    new_leads = await service.list_leads(tenant_id=tenant_id, status="new")
    assert [row["id"] for row in new_leads] == [lead["id"]]

    fetched = await service.get_lead(tenant_id=tenant_id, lead_id=lead["id"])
    assert fetched is not None
    assert fetched["customer_email"] == "sam@example.com"


async def test_leads_are_tenant_isolated(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    first = await _tenant(superuser_conn, "leads-first")
    second = await _tenant(superuser_conn, "leads-second")

    lead = await service.create_lead(
        tenant_id=first,
        intent="contact",
        source="walk_in",
        customer_name="First tenant",
    )

    assert await service.list_leads(tenant_id=second) == []
    assert await service.get_lead(tenant_id=second, lead_id=lead["id"]) is None


async def test_lead_offering_must_belong_to_the_tenant(
    app_pool: None, superuser_conn: asyncpg.Connection[Any]
) -> None:
    first = await _tenant(superuser_conn, "leads-offering-first")
    second = await _tenant(superuser_conn, "leads-offering-second")
    offering_id = await superuser_conn.fetchval(
        "insert into offerings (tenant_id, name, price_cents) "
        "values ($1, 'Repair', 500) returning id",
        first,
    )

    created = await service.create_lead(
        tenant_id=first, intent="quote", offering_id=offering_id, customer_name="Sam"
    )
    assert created["offering_id"] == offering_id

    with pytest.raises(service.LeadValidationError):
        await service.create_lead(
            tenant_id=second, intent="quote", offering_id=offering_id, customer_name="Sam"
        )
