"use client";

import { useMemo } from "react";

import { Card } from "@/components/ui/Card";
import { Container } from "@/components/ui/Container";
import { EmptyState } from "@/components/ui/EmptyState";
import { ScreenTopbar } from "@/components/ui/ScreenTopbar";
import type { OrderSummaryResponse } from "@/lib/api-schemas";
import { formatCents } from "@/lib/money";
import {
  formatMoment,
  fulfillmentLabel,
  groupByDay,
  workLabel,
} from "@/lib/schedule";
import { errorMessage, useApiQuery } from "@/lib/useApiQuery";
import { useScrollRestoration } from "@/lib/useScrollRestoration";

interface TenantMe {
  ordering?: {
    labels?: Partial<Record<string, string>>;
    defaults?: { timezone?: string };
  };
}

/**
 * 32 slice D / D53: the calendar is a projection over orders with a time.
 * Read-only on purpose - slice G adds the Work tabs, booking tools, and the
 * board. Day buckets use the tenant timezone so a 09:00 appointment stays on
 * the same day for an owner in another country.
 */
export default function CalendarPage() {
  const scrollRef = useScrollRestoration<HTMLDivElement>("/work/calendar");
  const schedule = useApiQuery<OrderSummaryResponse[]>("/api/schedule");
  const tenant = useApiQuery<TenantMe>("/api/tenants/me");
  const label = workLabel(tenant.data?.ordering);
  const timezone =
    tenant.data?.ordering?.defaults?.timezone ??
    Intl.DateTimeFormat().resolvedOptions().timeZone ??
    "UTC";
  const now = useMemo(() => new Date(), []);
  const days = useMemo(
    () => groupByDay(schedule.data ?? [], timezone, now),
    [schedule.data, timezone, now],
  );
  const loading = schedule.data === undefined && schedule.error === null;
  const error = errorMessage(schedule.error, "Could not load the calendar.");

  return (
    <main className="flex h-full min-h-0 flex-col overflow-hidden bg-surface">
      <ScreenTopbar title={label} back={false} />
      <div
        ref={scrollRef}
        data-testid="calendar-scroll"
        className="min-h-0 flex-1 overflow-y-auto"
      >
        <Container>
          {loading ? (
            <p className="py-8 text-body-sm text-text-secondary">Loading the calendar...</p>
          ) : null}
          {error ? (
            <p role="alert" className="py-8 text-body-sm text-danger">
              {error}
            </p>
          ) : null}
          {!loading && !error && days.length === 0 ? (
            <EmptyState
              title={`No ${label.toLowerCase()} scheduled`}
              description="Anything with a time in the next seven days appears here."
            />
          ) : null}
          {days.map((day) => (
            <section key={day.key} className="mt-6" data-testid="calendar-day">
              <h2 className="text-card-hl font-semibold text-text">{day.label}</h2>
              <div className="mt-2 flex flex-col gap-2">
                {day.orders.map((order) => {
                  const detail = [order.status, fulfillmentLabel(order.fulfillment_mode)]
                    .filter(Boolean)
                    .join(" · ");
                  return (
                    <Card
                      key={order.id}
                      className="flex items-start justify-between gap-4"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                          <span className="text-body-sm font-semibold text-text">
                            {formatMoment(order, timezone)}
                          </span>
                          <span className="text-meta text-text-secondary">
                            {order.ref_code}
                          </span>
                        </div>
                        <p className="mt-1 text-body-sm text-text-secondary">{detail}</p>
                      </div>
                      {order.total_cents !== null ? (
                        <span className="shrink-0 text-body-sm font-medium text-text">
                          {formatCents(order.total_cents)}
                        </span>
                      ) : null}
                    </Card>
                  );
                })}
              </div>
            </section>
          ))}
          <div className="h-8" />
        </Container>
      </div>
    </main>
  );
}
