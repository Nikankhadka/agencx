"""Owner and public payment routes.

Owner routes use ``require_owner`` and run inside ``tenant_context``; RLS is
the second boundary. The public pay read resolves the tenant by slug, then
reads the one payment as the customer role - it returns no card data and no
payment id, only what the pay page renders.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.features.payments import service
from app.features.payments.schemas import (
    PaymentResponse,
    PaymentState,
    PublicPaymentResponse,
    RefundRequest,
)
from app.features.tenants import service as tenants_service
from app.shared import auth

router = APIRouter(prefix="/api/payments", tags=["payments"])
public_router = APIRouter(prefix="/api/public", tags=["public"])

Owner = Annotated[auth.AuthedTenantAdmin, Depends(auth.require_owner)]


def _not_found(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


@router.get("", response_model=list[PaymentResponse])
async def list_payments(owner: Owner, state: PaymentState | None = None) -> list[PaymentResponse]:
    rows = await service.list_payments(tenant_id=owner.tenant_id, state=state, role=owner.role)
    return [PaymentResponse(**row) for row in rows]


@router.post("/{payment_id}/mark-paid", response_model=PaymentResponse)
async def mark_payment_paid(payment_id: UUID, owner: Owner) -> PaymentResponse:
    try:
        row = await service.mark_payment_paid(
            tenant_id=owner.tenant_id, payment_id=payment_id, role=owner.role
        )
    except service.PaymentNotFound as exc:
        raise _not_found("payment not found") from exc
    except service.PaymentOrderNotFound as exc:
        raise _not_found("order not found") from exc
    return PaymentResponse(**row)


@router.post("/{payment_id}/refund", response_model=PaymentResponse)
async def refund_payment(
    payment_id: UUID, owner: Owner, body: RefundRequest | None = None
) -> PaymentResponse:
    try:
        row = await service.refund(
            tenant_id=owner.tenant_id,
            payment_id=payment_id,
            amount_cents=None if body is None else body.amount_cents,
            role=owner.role,
        )
    except service.PaymentNotFound as exc:
        raise _not_found("payment not found") from exc
    except service.PaymentOrderNotFound as exc:
        raise _not_found("order not found") from exc
    except service.PaymentConflict as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return PaymentResponse(**row)


@public_router.get("/tenant/{slug}/payment/{payment_id}", response_model=PublicPaymentResponse)
async def get_public_payment(slug: str, payment_id: UUID) -> PublicPaymentResponse:
    tenant = await tenants_service.resolve_slug(slug)
    if tenant is None:
        raise _not_found("unknown tenant slug")
    row = await service.public_payment(tenant_id=tenant["id"], slug=slug, payment_id=payment_id)
    if row is None:
        raise _not_found("payment not found")
    return PublicPaymentResponse(business_name=str(tenant["name"]), **row)
