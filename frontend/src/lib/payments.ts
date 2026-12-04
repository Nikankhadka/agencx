/**
 * 32 slice E: the Money screen's browser-free grouping and labels.
 *
 * The page reads the ledger per state and merges it into one list; the helper
 * splits it into what is still to collect, what has been collected, and refunds.
 * Grouping lives here so the rule is unit-tested (the repo has no DOM test
 * environment) and the page only renders what these functions return.
 */

import type { PaymentResponse } from "./api-schemas";

export interface PaymentGroups {
  toCollect: PaymentResponse[];
  collected: PaymentResponse[];
  refunds: PaymentResponse[];
}

const OPEN_STATES = new Set(["due", "processing"]);

export function groupPayments(payments: PaymentResponse[]): PaymentGroups {
  const groups: PaymentGroups = { toCollect: [], collected: [], refunds: [] };
  for (const payment of payments) {
    if (payment.kind === "refund" || payment.state === "refunded") {
      groups.refunds.push(payment);
    } else if (OPEN_STATES.has(payment.state)) {
      groups.toCollect.push(payment);
    } else if (payment.state === "paid") {
      groups.collected.push(payment);
    }
  }
  return groups;
}

export function paymentKindLabel(kind: string): string {
  switch (kind) {
    case "deposit":
      return "Deposit";
    case "balance":
      return "Balance";
    case "full":
      return "Payment";
    case "refund":
      return "Refund";
    default:
      return kind;
  }
}

/** A stable, locale-independent pay-page date; null when absent or invalid. */
export function formatPaymentDate(iso: string | null): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return new Intl.DateTimeFormat("en-AU", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(date);
}

/** The public pay page's whole view, mirroring PublicPaymentResponse. */
export interface PublicPayment {
  business_name: string;
  slug: string;
  order_ref: string;
  kind: string;
  amount_cents: number;
  currency: string;
  state: string;
  paid_at: string | null;
}
