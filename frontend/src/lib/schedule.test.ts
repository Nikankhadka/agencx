import { describe, expect, it } from "vitest";

import {
  dayKey,
  dayLabel,
  formatMoment,
  formatTime,
  fulfillmentLabel,
  groupByDay,
  scheduleMoment,
  workLabel,
  type ScheduleOrder,
} from "./schedule";

function order(overrides: Partial<ScheduleOrder>): ScheduleOrder {
  return {
    id: "order-1",
    ref_code: "O-1",
    status: "Confirmed",
    state: "confirmed",
    fulfillment_mode: "pickup",
    time_mode: "slot",
    starts_at: null,
    ends_at: null,
    promise_at: null,
    total_cents: 1200,
    timezone: null,
    ...overrides,
  };
}

describe("schedule helpers", () => {
  it("uses starts_at before promise_at", () => {
    expect(scheduleMoment(order({ starts_at: "2026-12-07T09:00:00Z" }))).toBe(
      "2026-12-07T09:00:00Z",
    );
    expect(
      scheduleMoment(
        order({
          starts_at: null,
          promise_at: "2026-12-07T10:00:00Z",
        }),
      ),
    ).toBe("2026-12-07T10:00:00Z");
    expect(scheduleMoment(order({}))).toBeNull();
  });

  it("buckets by the tenant timezone, not UTC", () => {
    const late = order({
      id: "late",
      starts_at: "2026-12-06T22:00:00Z", // 2026-12-07 09:00 Sydney
    });
    const earlyNextDay = order({
      id: "next",
      starts_at: "2026-12-07T14:00:00Z", // 2026-12-08 01:00 Sydney
    });
    const now = new Date("2026-12-06T20:00:00Z"); // 07:00 Sydney

    const days = groupByDay([earlyNextDay, late], "Australia/Sydney", now);

    expect(days.map((day) => day.key)).toEqual(["2026-12-07", "2026-12-08"]);
    expect(days.map((day) => day.label)).toEqual(["Today", "Tomorrow"]);
    expect(days[0]?.orders.map((entry) => entry.id)).toEqual(["late"]);
    expect(dayKey("2026-12-06T22:00:00Z", "Australia/Sydney")).toBe("2026-12-07");
    expect(dayKey("2026-12-06T22:00:00Z", "UTC")).toBe("2026-12-06");
  });

  it("drops rows with no time and keeps chronological order", () => {
    const later = order({ id: "later", starts_at: "2026-12-07T11:00:00Z" });
    const earlier = order({ id: "earlier", starts_at: "2026-12-07T09:00:00Z" });
    const untimed = order({ id: "untimed" });

    const days = groupByDay([later, untimed, earlier], "UTC", new Date("2026-12-07T08:00:00Z"));

    expect(days).toHaveLength(1);
    expect(days[0]?.orders.map((entry) => entry.id)).toEqual(["earlier", "later"]);
  });

  it("labels a day in the tenant timezone", () => {
    expect(dayLabel("2026-12-07T09:00:00Z", "UTC", new Date("2026-12-07T08:00:00Z"))).toBe(
      "Today",
    );
    expect(dayLabel("2026-12-08T09:00:00Z", "UTC", new Date("2026-12-07T08:00:00Z"))).toBe(
      "Tomorrow",
    );
    expect(dayLabel("2026-12-10T09:00:00Z", "UTC", new Date("2026-12-07T08:00:00Z"))).toBe(
      "Thursday 10 December",
    );
    expect(formatTime("2026-12-06T22:00:00Z", "Australia/Sydney")).toContain("9:00");
  });

  it("treats the next tenant calendar day as tomorrow across DST", () => {
    // Sydney falls back on 2026-04-05, so that day is 25 hours long. At 00:30
    // local, 24 hours later is still the same local day; the label must use the
    // next calendar day key instead.
    const now = new Date("2026-04-04T13:30:00Z"); // 2026-04-05 00:30 AEDT
    expect(dayLabel("2026-04-06T09:00:00Z", "Australia/Sydney", now)).toBe("Tomorrow");
  });

  it("renders a window order as a time range", () => {
    const label = formatMoment(
      order({
        time_mode: "window",
        starts_at: "2026-12-07T14:00:00Z",
        ends_at: "2026-12-07T16:00:00Z",
      }),
      "UTC",
    );
    expect(label).toContain("2:00");
    expect(label).toContain("4:00");
    expect(label).toContain(" - ");
    expect(
      formatMoment(
        order({
          time_mode: "slot",
          starts_at: "2026-12-07T14:00:00Z",
          ends_at: "2026-12-07T16:00:00Z",
        }),
        "UTC",
      ),
    ).not.toContain(" - ");
  });

  it("falls back to the neutral Work label", () => {
    expect(workLabel()).toBe("Work");
    expect(workLabel({ labels: { work: "  " } })).toBe("Work");
    expect(workLabel({ labels: { work: "Orders" } })).toBe("Orders");
  });

  it("turns fulfillment keys into owner words", () => {
    expect(fulfillmentLabel("in_house")).toBe("Eat in");
    expect(fulfillmentLabel("pickup")).toBe("Pickup");
    expect(fulfillmentLabel(null)).toBe("");
    expect(fulfillmentLabel("kerbside")).toBe("kerbside");
  });
});
