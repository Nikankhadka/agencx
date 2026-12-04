import { describe, expect, it } from "vitest";

import type { PaymentResponse } from "./api-schemas";
import {
  formatPaymentDate,
  groupPayments,
  paymentKindLabel,
} from "./payments";

const NOW = "2026-12-04T00:00:00Z";

function payment(overrides: Partial<PaymentResponse>): PaymentResponse {
  return {
    id: "00000000-0000-0000-0000-000000000000",
    order_id: "00000000-0000-0000-0000-000000000001",
    order_ref: "O-TEST",
    quote_id: null,
    kind: "full",
    amount_cents: 1000,
    currency: "AUD",
    state: "due",
    provider: "ledger",
    provider_ref: null,
    paid_at: null,
    created_at: NOW,
    updated_at: NOW,
    ...overrides,
  };
}

describe("groupPayments", () => {
  it("splits due rows, collected rows, and refunds", () => {
    const groups = groupPayments([
      payment({ id: "due", state: "due" }),
      payment({ id: "processing", state: "processing" }),
      payment({ id: "paid", state: "paid", paid_at: NOW }),
      payment({ id: "refund", kind: "refund", state: "refunded", paid_at: NOW }),
    ]);

    expect(groups.toCollect.map((row) => row.id)).toEqual(["due", "processing"]);
    expect(groups.collected.map((row) => row.id)).toEqual(["paid"]);
    expect(groups.refunds.map((row) => row.id)).toEqual(["refund"]);
  });

  it("keeps a refund row in refunds even if its state is unexpected", () => {
    const groups = groupPayments([
      payment({ id: "odd-refund", kind: "refund", state: "paid" }),
    ]);
    expect(groups.refunds.map((row) => row.id)).toEqual(["odd-refund"]);
    expect(groups.collected).toEqual([]);
  });

  it("drops a failed row rather than pretending it is collectable", () => {
    const groups = groupPayments([payment({ state: "failed" })]);
    expect(groups.toCollect).toEqual([]);
    expect(groups.collected).toEqual([]);
    expect(groups.refunds).toEqual([]);
  });
});

describe("paymentKindLabel", () => {
  it("names every ledger kind in product language", () => {
    expect(paymentKindLabel("deposit")).toBe("Deposit");
    expect(paymentKindLabel("balance")).toBe("Balance");
    expect(paymentKindLabel("full")).toBe("Payment");
    expect(paymentKindLabel("refund")).toBe("Refund");
  });
});

describe("formatPaymentDate", () => {
  it("formats a paid date and degrades cleanly", () => {
    expect(formatPaymentDate("2026-12-04T10:00:00Z")).toContain("2026");
    expect(formatPaymentDate(null)).toBeNull();
    expect(formatPaymentDate("not-a-date")).toBeNull();
  });
});
