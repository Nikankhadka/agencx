"""Owner lead routes. Slice B ships the read side; the quote route lands later."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.features.leads import service
from app.features.leads.schemas import LeadResponse
from app.shared import auth

router = APIRouter(prefix="/api/leads", tags=["leads"])


@router.get("", response_model=list[LeadResponse])
async def list_leads(
    owner: Annotated[auth.AuthedTenantAdmin, Depends(auth.require_owner)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[LeadResponse]:
    try:
        rows = await service.list_leads(
            tenant_id=owner.tenant_id,
            status=status_filter,
            limit=limit,
            role=owner.role,
        )
    except service.LeadValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return [LeadResponse(**row) for row in rows]
