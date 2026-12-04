// Friendly aliases for the backend response/request models, sourced from the
// generated OpenAPI types (src/lib/api-types.ts). Import these in pages instead
// of re-declaring a shape by hand - if the backend model changes, the type
// changes here and every consumer fails to typecheck instead of drifting
// silently. Regenerate the underlying types with `npm run gen:types`.
import type { components } from "./api-types";

type Schemas = components["schemas"];

export type ConversationSummary = Schemas["ConversationSummary"];
// RF-14/D38: the queue list is an envelope now - the page of items, the server
// total "Load more" counts down against, and the per-tab counts.
export type ConversationListResponse = Schemas["ConversationListResponse"];
export type ConversationCounts = Schemas["ConversationCounts"];
export type ConversationDetail = Schemas["ConversationDetail"];
export type MessageDetail = Schemas["MessageDetail"];
export type ToolCallDetail = Schemas["ToolCallDetail"];
export type DocumentResponse = Schemas["DocumentResponse"];
export type PublicMessage = Schemas["PublicMessage"];
export type TenantResolveResponse = Schemas["TenantResolveResponse"];
export type CostDashboard = Schemas["CostDashboard"];
export type EvalDashboard = Schemas["EvalDashboard"];
export type EscalationResponse = Schemas["EscalationResponse"];
export type PricingRuleResponse = Schemas["PricingRuleResponse"];
export type PlatformMetrics = Schemas["PlatformMetrics"];
export type TenantSummary = Schemas["TenantSummary"];
export type BookingPage = Schemas["BookingPageResponse"];
// The editable profile slice and the PATCH body for it - shared by the
// business details screen and both of its edit sheets.
export type BusinessProfile = Schemas["BusinessProfile"];
export type ProfileUpdate = Schemas["ProfileUpdate"];
// W-11c: the onboarding batch save answers with every published/failed
// document id plus the surviving candidates. The candidates come back in the
// Output shape (fields optional, pydantic defaults omitted) - pages normalize
// to the local PendingOffering shape at the API boundary.
export type OnboardingKnowledgeBatchResponse =
  Schemas["OnboardingKnowledgeBatchResponse"];
export type PendingOfferingOutput = Schemas["PendingOffering-Output"];
// 32 slice D: the calendar projection is the same order summary shape the Work
// list uses, so the calendar page and the orders board cannot drift.
export type OrderSummaryResponse = Schemas["OrderSummaryResponse"];
// 32 slice E: the payments ledger and the public pay page.
export type PaymentResponse = Schemas["PaymentResponse"];
export type PublicPaymentResponse = Schemas["PublicPaymentResponse"];
