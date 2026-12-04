"""Owner order routes: the Work list, one order with its lines, and the seven
state actions. Transitions live in service.py; this module only maps domain
outcomes to 404/409.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.features.orders import service
from app.features.orders.schemas import OrderResponse, OrderSummaryResponse
from app.features.payments import service as payments_service
from app.shared import auth

router = APIRouter(prefix="/api/orders", tags=["orders"])

Owner = Annotated[auth.AuthedTenantAdmin, Depends(auth.require_owner)]


@router.get("", response_model=list[OrderSummaryResponse])
async def list_orders(
    owner: Owner,
    state: str | None = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[OrderSummaryResponse]:
    rows = await service.list_orders(
        tenant_id=owner.tenant_id,
        state=state,
        from_=from_,
        to=to,
        limit=limit,
        role=owner.role,
    )
    return [OrderSummaryResponse(**row) for row in rows]


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(order_id: UUID, owner: Owner) -> OrderResponse:
    row = await service.get_order(tenant_id=owner.tenant_id, order_id=order_id, role=owner.role)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="order not found")
    return OrderResponse(**row)


async def _run_action(owner: auth.AuthedTenantAdmin, order_id: UUID, action: str) -> OrderResponse:
    try:
        row = await service.apply_action(
            tenant_id=owner.tenant_id, order_id=order_id, action=action, role=owner.role
        )
    except service.OrderNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="order not found"
        ) from exc
    except service.InvalidOrderTransition as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return OrderResponse(**row)


@router.post("/{order_id}/mark-paid", response_model=OrderResponse)
async def mark_order_paid(order_id: UUID, owner: Owner) -> OrderResponse:
    try:
        row = await payments_service.mark_order_paid(
            tenant_id=owner.tenant_id, order_id=order_id, role=owner.role
        )
    except payments_service.PaymentOrderNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="order not found"
        ) from exc
    return OrderResponse(**row)


@router.post("/{order_id}/accept", response_model=OrderResponse)
async def accept_order(order_id: UUID, owner: Owner) -> OrderResponse:
    return await _run_action(owner, order_id, "accept")


@router.post("/{order_id}/decline", response_model=OrderResponse)
async def decline_order(order_id: UUID, owner: Owner) -> OrderResponse:
    return await _run_action(owner, order_id, "decline")


@router.post("/{order_id}/ready", response_model=OrderResponse)
async def ready_order(order_id: UUID, owner: Owner) -> OrderResponse:
    return await _run_action(owner, order_id, "ready")


@router.post("/{order_id}/fulfill", response_model=OrderResponse)
async def fulfill_order(order_id: UUID, owner: Owner) -> OrderResponse:
    return await _run_action(owner, order_id, "fulfill")


@router.post("/{order_id}/complete", response_model=OrderResponse)
async def complete_order(order_id: UUID, owner: Owner) -> OrderResponse:
    return await _run_action(owner, order_id, "complete")


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(order_id: UUID, owner: Owner) -> OrderResponse:
    return await _run_action(owner, order_id, "cancel")


@router.post("/{order_id}/no-show", response_model=OrderResponse)
async def no_show_order(order_id: UUID, owner: Owner) -> OrderResponse:
    return await _run_action(owner, order_id, "no_show")
