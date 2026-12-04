import { redirect } from "next/navigation";

/**
 * 32 slice D: Work opens on the calendar for now. Slice G owns the Work tabs
 * (Board/Calendar/Requests/Products) and the four-destination nav; until then
 * this route is a single read-only projection.
 */
export default function WorkPage() {
  redirect("/work/calendar");
}
