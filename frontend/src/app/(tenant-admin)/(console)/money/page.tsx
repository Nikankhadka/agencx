"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/EmptyState";
import { ScreenTopbar } from "@/components/ui/ScreenTopbar";
import { apiFetch } from "@/lib/api";
import type { PaymentResponse } from "@/lib/api-schemas";
import { formatCents } from "@/lib/money";
import {
  groupPayments,
  paymentKindLabel,
  type PaymentGroups,
} from "@/lib/payments";
import { errorMessage, useApiQuery } from "@/lib/useApiQuery";
import { useScrollRestoration } from "@/lib/useScrollRestoration";

interface PaymentSectionProps {
  title: string;
  description: string;
  payments: PaymentResponse[];
  onMarkPaid?: (payment: PaymentResponse) => void;
  markingId?: string | null;
}

function PaymentSection({
  title,
  description,
  payments,
  onMarkPaid,
  markingId,
}: PaymentSectionProps) {
  if (payments.length === 0) return null;
  return (
    <section className="mt-6" data-testid="money-section">
      <h2 className="text-card-hl font-semibold text-text">{title}</h2>
      <p className="mt-1 text-meta text-text-secondary">{description}</p>
      <div className="mt-2 flex flex-col gap-2">
        {payments.map((payment) => (
          <Card
            key={payment.id}
            className="flex items-center justify-between gap-4"
          >
            <div className="min-w-0">
              <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                <span className="text-body-sm font-semibold text-text">
                  {payment.order_ref}
                </span>
                <span className="text-meta text-text-secondary">
                  {paymentKindLabel(payment.kind)}
                </span>
              </div>
              <p className="mt-1 text-meta text-text-secondary">
                {payment.state === "paid"
                  ? "Collected"
                  : payment.state === "refunded"
                    ? "Refunded"
                    : "Waiting to be collected"}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              <span className="text-body-sm font-medium text-text">
                {formatCents(payment.amount_cents)}
              </span>
              {onMarkPaid ? (
                <Button
                  type="button"
                  size="sm"
                  onClick={() => onMarkPaid(payment)}
                  loading={markingId === payment.id}
                >
                  Mark paid
                </Button>
              ) : null}
            </div>
          </Card>
        ))}
      </div>
    </section>
  );
}

/**
 * 32 slice E: the Money ledger. Three groups over three capped state reads - To
 * collect, Collected, and Refunds - merged client-side. Each state read is
 * capped at 200; pagination per state arrives with slice G's console pass. Mark
 * paid is the owner's ledger action: it settles the order's open rows, then the
 * lists refetch. Slice G owns the nav entry; until then this screen is reachable
 * at /money.
 */
export default function MoneyPage() {
  const scrollRef = useScrollRestoration<HTMLDivElement>("/money");
  const due = useApiQuery<PaymentResponse[]>("/api/payments?state=due");
  const paid = useApiQuery<PaymentResponse[]>("/api/payments?state=paid");
  const refunded = useApiQuery<PaymentResponse[]>("/api/payments?state=refunded");
  const queries = [due, paid, refunded];
  const [markingId, setMarkingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const groups: PaymentGroups = groupPayments(
    queries.flatMap((query) => query.data ?? []),
  );
  const loading = queries.some(
    (query) => query.data === undefined && query.error === null,
  );
  const error = errorMessage(
    queries.find((query) => query.error)?.error ?? null,
    "Could not load the payments ledger.",
  );
  const empty =
    !loading &&
    !error &&
    groups.toCollect.length === 0 &&
    groups.collected.length === 0 &&
    groups.refunds.length === 0;

  async function markPaid(payment: PaymentResponse) {
    setMarkingId(payment.id);
    setActionError(null);
    try {
      await apiFetch(`/api/orders/${payment.order_id}/mark-paid`, {
        method: "POST",
      });
      await Promise.all(queries.map((query) => query.refetch()));
    } catch (cause) {
      setActionError(errorMessage(cause, "Could not mark this payment paid."));
    } finally {
      setMarkingId(null);
    }
  }

  return (
    <main className="flex h-full min-h-0 flex-col overflow-hidden bg-surface">
      <ScreenTopbar title="Money" back={false} />
      <div
        ref={scrollRef}
        data-testid="money-scroll"
        className="min-h-0 flex-1 overflow-y-auto"
      >
        <Container>
          {loading ? (
            <p className="py-8 text-body-sm text-text-secondary">
              Loading the ledger...
            </p>
          ) : null}
          {error ? (
            <p role="alert" className="py-8 text-body-sm text-danger">
              {error}
            </p>
          ) : null}
          {actionError ? (
            <p role="alert" className="pt-4 text-body-sm text-danger">
              {actionError}
            </p>
          ) : null}
          {empty ? (
            <EmptyState
              title="No payments yet"
              description="When an order is confirmed, what is due appears here."
            />
          ) : null}
          <PaymentSection
            title="To collect"
            description="Cash, bank, or terminal payments still due."
            payments={groups.toCollect}
            onMarkPaid={markPaid}
            markingId={markingId}
          />
          <PaymentSection
            title="Collected"
            description="Money already received."
            payments={groups.collected}
          />
          <PaymentSection
            title="Refunds"
            description="Money returned to the customer."
            payments={groups.refunds}
          />
          <div className="h-8" />
        </Container>
      </div>
    </main>
  );
}
