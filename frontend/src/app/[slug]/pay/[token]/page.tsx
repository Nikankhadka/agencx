import { Card } from "@/components/ui/Card";
import { Container } from "@/components/ui/Container";
import { formatCents } from "@/lib/money";
import { formatPaymentDate, paymentKindLabel } from "@/lib/payments";
import { resolvePublicPayment } from "@/lib/tenant";

/**
 * 32 slice E: the read-only pay page. No card form and no charge happens here:
 * the business records cash, bank, or terminal payments in person, and this
 * page states what is due. The token is the payment id for now; a signed token
 * replaces it when provider payment links arrive.
 */
export default async function PayPage({
  params,
}: {
  params: Promise<{ slug: string; token: string }>;
}) {
  const { slug, token } = await params;
  const payment = await resolvePublicPayment(slug, token);

  if (!payment) {
    return (
      <main className="flex min-h-dvh flex-col items-center justify-center bg-bg py-8">
        <Container>
          <Card padding="roomy">
            <h1 className="text-title-2 font-semibold text-text">
              There is no payment here.
            </h1>
            <p className="mt-2 text-body text-text-secondary">
              This payment link is not valid. Check the link with the business.
            </p>
          </Card>
        </Container>
      </main>
    );
  }

  const paidOn = formatPaymentDate(payment.paid_at);
  const due = payment.state === "due" || payment.state === "processing";

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-bg py-8">
      <Container>
        <Card padding="roomy">
          <p className="text-meta text-text-secondary">{payment.business_name}</p>
          <div className="mt-2 flex flex-wrap items-baseline justify-between gap-2">
            <h1 className="text-title-2 font-semibold text-text">
              {payment.order_ref}
            </h1>
            <span className="text-meta text-text-secondary">
              {paymentKindLabel(payment.kind)}
            </span>
          </div>

          <p className="mt-6 text-display-sm font-semibold text-text">
            {formatCents(payment.amount_cents)}
          </p>

          {due ? (
            <>
              <h2 className="mt-6 text-card-hl font-semibold text-text">
                Pay in person
              </h2>
              <p className="mt-2 text-body-sm text-text-secondary">
                This business records payments in person. Nothing is charged on
                this page.
              </p>
            </>
          ) : null}

          {payment.state === "paid" ? (
            <>
              <h2 className="mt-6 text-card-hl font-semibold text-text">Paid</h2>
              <p className="mt-2 text-body-sm text-text-secondary">
                {paidOn ? `Paid on ${paidOn}.` : "This payment has been paid."}
              </p>
            </>
          ) : null}

          {payment.state === "refunded" ? (
            <>
              <h2 className="mt-6 text-card-hl font-semibold text-text">
                Refunded
              </h2>
              <p className="mt-2 text-body-sm text-text-secondary">
                {paidOn
                  ? `Refunded on ${paidOn}.`
                  : "This payment has been refunded."}
              </p>
            </>
          ) : null}

          {payment.state === "failed" ? (
            <>
              <h2 className="mt-6 text-card-hl font-semibold text-text">
                This payment is not available.
              </h2>
              <p className="mt-2 text-body-sm text-text-secondary">
                Check with the business.
              </p>
            </>
          ) : null}
        </Card>
      </Container>
    </main>
  );
}
