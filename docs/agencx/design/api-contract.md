# Agencx API contract

## Errors

JSON errors use RFC 9457 Problem Details with media type
`application/problem+json`:

```json
{
  "type": "about:blank",
  "title": "Validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "urn:agencx:request:<request_id>",
  "code": "validation_failed",
  "request_id": "<request_id>",
  "errors": [{"pointer": "/field", "code": "required", "detail": "Field is required."}]
}
```

Malformed JSON is `400 malformed_request`. Semantic validation is `422
validation_failed`. Authentication is `401 unauthenticated` with
`WWW-Authenticate: Bearer`; authorization, missing resources, conflicts, rate
limits, upstream failures, and operational failures use stable local codes and
safe details. Rate limits include `Retry-After`.

Successful responses remain resource-oriented: reads and updates use 200,
creation uses 201, and successful commands or deletions use 204 with no body.
SSE failures after a stream starts use an `error` event containing `code`, safe
`detail`, and `request_id`.

The generated frontend OpenAPI types are refreshed with `npm run gen:types` and
checked without writing with `npm run gen:types -- --check`.

## Knowledge review contract (Phase 13, W-8)

The Phase 13 refinements (`../../archive/phase1-complete/13-walkthrough.md`, amended 2026-09-05)
define the contract used by onboarding and later knowledge review.

- **Draft offering identity, description, provenance, and source references.**
  `PendingOffering` carries a stable opaque `candidate_id`, description, price,
  provenance, and references to the source
  blocks that support the name, description, and price, so edits cannot
  migrate between items and every figure resolves deterministically (W-6,
  W-8).
- **Preserved complex-price context and explicit review issues.** Ranges,
  "from" prices, units, variants, bundles, surcharges, and currency stay
  surfaced with their source wording, with a review flag distinguishing
  absent, ambiguous, and conflicting prices (W-6).
- **Possible-match relationships and owner resolutions.** Proposed duplicate
  pairs and their owner decision (combine with which retained values, or keep
  both) round-trip on the existing save boundary; unresolved suggestions stay
  separate and saving never implies a merge (W-8).
- **Compatible defaults for existing drafts.** Drafts without the new
  metadata keep working and are not migrated eagerly; the new fields read
  through defaults (W-6/W-8 record compatibility).
- **Consistent candidate merge behavior across client and server.** One shared
  precedence policy is applied by both sides; the wire shape documents it
  rather than letting the two disagree (W-6).
- **Original source evidence.** `GET /api/knowledge/records/{document_id}/source`
  is owner-only and returns extracted original source text on demand. A legacy
  record returns its saved reviewed text with `is_fallback: true`.
- **Correction semantics through the existing onboarding message/update
  boundaries.** A turn that corrects previously captured fields is expressed
  through the existing onboarding message/update shapes; no new correction
  endpoint is planned (W-9).

## Resumable owner input and normalized offerings

The onboarding record is the authoritative private checkpoint. Every accepted
message, fixed selection, pending name confirmation, and offering review
decision is written to `tenant_config.config->onboarding` before the response
returns. `revision`, `last_action_key`, and `last_action_fingerprint` make a
retry converge on the same checkpoint instead of advancing twice.

- `POST /api/onboarding/message` accepts exactly one of `text`, `selection`,
  `resume`, or a typed `correction`. No beat exposes a `Skip for now` chip
  (20): the two-ask cap resolves an unanswered optional beat by default, or to
  `skipped` for the owner's name, and a required beat defers then pauses. The
  `skip` field and its `__skip__` sentinel are gone. The name beat carries a
  dashed `Skip` chip, which resolves the same words deterministically.
- The source ask is not a beat: it is the second stage, holding
  `knowledge_pending`, and it carries an always-visible `Skip for now` chip
  submitting `{selection: {beat: "knowledge", values: ["skip"]}}`. It is
  answered before the required beats, declining it never gates go-live, and
  typing "skip" still works.
- Name proposals expose `pending_confirmation`. `Yes` commits the exact
  proposal; `No` is a client-only edit affordance; a replacement is shape
  checked and then receives a constrained plausibility verdict without being
  rewritten.
- Profile `services` is a normalized `string[]`, with a compatibility reader
  for legacy strings. It is required (20), and each entry may carry the
  owner's own rough price text, copied verbatim - it is an overview, never the
  priced catalog, and nothing parses or quotes from it. The storefront and the
  owner's booking page both publish it as a list. `PendingOffering` retains source wording, proposed
  category, description origin, review status, and provenance.
- `GET /api/onboarding/suggestions` returns only pending private candidates.
  `PUT /api/onboarding/suggestions` stores owner review decisions and publishes
  approved candidates immediately for an already-live tenant.
- `offering_categories` is tenant-scoped and RLS protected. An offering accepts
  `category_ids: UUID[]` plus `primary_category_id: UUID | null`; duplicate IDs,
  a primary outside the list, and malformed combinations are rejected. On a
  PATCH, omitted category fields preserve membership and an explicit empty list
  clears it. When a non-empty list omits the primary, its first item becomes
  primary.
- Offering, booking-page, storefront, and catalog responses return
  `categories: [{id, name, position, is_primary}]`, primary first. The singular
  `category` and `category_id` fields remain during the compatibility window and
  mirror the primary membership.
- `GET /api/business/offering-categories` returns category objects with an
  active `offering_count`. `POST /api/business/offering-categories` creates an
  explicit owner-confirmed category; PATCH renames and DELETE removes it.
  Normalized create or rename collisions return 409. Missing and cross-tenant
  IDs return 404.
- Deleting a primary category promotes the remaining lowest-position
  membership. Deleting the final membership leaves the offering Uncategorized.
  A model's `proposed_category` is private review metadata only: persistence
  requires an owner-confirmed category selection or explicit creation.

Unapproved candidates never enter `offerings`, the storefront, or customer
context. Go live publishes only approved candidates; optional unreviewed drafts
remain private and can be opened later from Home or What you offer.

## Source-first onboarding and pricing wording (29)

- `POST /api/onboarding/source` is owner-only and multipart: one `file`. It
  validates through the knowledge screen's own upload edge (extension
  allowlist, 4MB cap, empty-file rejection), parses the file once, runs the
  document draft, offering extraction and the profile read together, merges
  the profile into empty fields only, checkpoints the record, and returns
  `OnboardingStateResponse`. A confirmed onboarding is `409`; a failed profile
  read does not fail the upload, so the document and its candidates still
  return.
- `OnboardingKnowledgeBatchRequest` gains an optional `profile:
  dict[str, str]`. Its keys are the `ProfileDraft` fields; an unknown key is
  `422 validation_failed` rather than a silent drop. The patch is written to
  both profile jsonb copies in the same checkpoint as the documents and
  offerings.
- `OnboardingStateResponse.missing_required: string[]` and the streamed `state`
  event carry the required beat labels the source did not answer, in beat
  order. Optional beats are excluded, because they resolve themselves later.
  The review sheet renders one "I'll ask next" note from this list and never
  empty rows.
- `PendingOffering` gains `pricing_wording` (string, 120-character cap) and
  `wording_options: string[]`. `pricing_wording` is mutually exclusive with
  `price_cents` at the draft layer as well as at the API; two differing source
  wordings set `wording_options` and `needs_review`, and the review save answers
  the same conflict message as a cents conflict. Cents stay integers in
  `price_options`; words stay words in `wording_options`.
- The `show_catalog` catalog payload carries `pricing_wording` on every
  offering beside `price_cents`, along with the existing category fields, so
  the card can show the owner's wording when there is no fixed amount.

## Link editing on the review sheet (31)

- `POST /api/onboarding/source/url` is owner-only JSON:
  `{url, replace_document_id?}` answers `{state: OnboardingStateResponse,
  document: KnowledgeRecord | null}`. The sheet needs the document's own
  candidates; the page needs the state, so one call answers both.
- The crawl goes through the site reader onboarding already uses
  (`knowledge_service.scrape_site`), never a single-page fetch. A `ValueError`
  from the reader is `422` with the stable failure category as its detail
  (`upstream_http`, `timeout`, `no_content`, `blocked_address`, and the rest of
  `_url_failure_code`); nothing is written and the old source is untouched. A
  relative or scheme-less URL is `422` from the knowledge module's
  `_absolute_url`. A confirmed onboarding is `409`.
- The document draft and the profile read run together under one deadline,
  exactly as the streamed URL turn does. A draft failure returns `document:
  null` with the unchanged state and deletes nothing. That deadline firing
  after the crawl is `504` with detail `timeout`; it writes nothing either.
- Replace semantics: `replace_document_id` switches the profile merge to
  `only_empty=False`, so the new site overwrites the fields it states. A field
  the new site omits keeps its current value in both cases, because
  `save_profile` never writes an absent value. Without `replace_document_id`
  the link is an added source and fills empty fields only.
- The replaced document is deleted only when the resolved document id differs
  from `replace_document_id` and the new row is a `draft`. The same address is
  the same source, so a re-read of it updates that row in place and no delete
  happens.
- A real replacement also reconciles the record's offerings: the new document's
  candidates are validated the same way the additive merge validates them, then
  `reconcile_replacement` keeps what another source or the owner still backs and
  drops what only the deleted document vouched for. It has no view of the
  sheet's in-session edits, so it passes no edited ids; the client's own
  `reconcileOfferings` pass still protects those, and the next batch save
  persists the surviving list. A same-URL re-read and an added link merge
  instead, because nothing was replaced.

No unrelated API redesign, new relational entities, or full pricing schema is
planned; the broader R-3 schema audit stays separate.

## Selling modes (32)

- `GET /api/onboarding/selling-mode/suggestion` is owner-only and answers the
  deterministic inference over what the source already left behind: the
  extracted profile, the offerings, their categories, and the document text.
  The body is `{mode, candidates, capabilities, labels, defaults, confidence,
  evidence, summary, config}`, where `config` is the stored block or `null`. No
  source, or a source with no mode signal, returns all four candidates at `low`
  confidence. No model call, no clock, and no random tie-break: the same
  material always produces the same suggestion.
- `GET /api/onboarding/selling-mode` is owner-only and answers
  `{config, summary}` for the stored `config.ordering`. An unconfirmed tenant
  is `{config: null, summary: null}`, not a `404`, because the review card has
  to be able to ask what is there before the owner has answered.
- `POST /api/onboarding/selling-mode` is owner-only JSON:
  `{mode, capabilities, labels, defaults?}`. It writes the record's
  `selling_mode` gate and `tenant_config.config.ordering` in one statement under
  the same revision compare-and-swap as every other onboarding write, so
  "asked" and "configured" cannot disagree. It is idempotent on its own body: a
  retried POST with the same payload returns the state it already produced
  instead of appending a second reply. `capabilities` is strict (an unknown
  axis is `422`); `labels` is tolerant (unknown keys are dropped; an omitted key
  keeps the mode preset's wording, and the neutral default only fills a key the
  preset does not name); `defaults` is strict one level down, with a
  closed key set, so an unknown default key or an out-of-range value is `422`.
  A confirmed onboarding is not a `409` here: the same route is the correction
  door, and a live tenant's POST rewrites the config without growing the
  transcript.
- `candidates` is additive because it is the list the card offers when the guess
  is not certain, so a medium or low inference needs no second request.
- `defaults` is additive because it ships the ordering values the tenant will
  run on, so the card starts its timing row from the stored value rather than a
  client-side copy of the constant. A client that predates either field keeps
  reading `mode`, `capabilities`, `labels`, and `summary` unchanged.

## Orders and leads (32, slice B)

All routes below are owner-only (`require_owner`) and run inside
`tenant_context`; RLS is the second boundary. Slice B ships reads plus the
seven order state actions. It does not ship order creation over HTTP,
`mark-paid`, scheduling, payments, capacity, availability, quote creation, or
`POST /api/leads/{id}/quote`; those are slices C-G.

- `GET /api/orders?state=&from=&to=&limit=` answers the Work list: an array of
  order summaries ordered newest first. `state` filters the canonical state,
  `from` / `to` bound `created_at` (ISO-8601), and `limit` is 1-200, default 50.
  A summary carries `id`, `ref_code` (`O-<base36>`), `kind`, `status` (the
  display label), `state`, `customer_ref`, `conversation_id`, `lead_id`,
  `quote_id`, `fulfillment_mode`, `time_mode`, `promise_at`, `starts_at`,
  `ends_at`, `timezone`, `acceptance_mode`, `total_cents`, `payment_state`,
  `details`, and the four lifecycle timestamps.
- `GET /api/orders/{id}` answers one order with its `lines` array. Each line
  carries `id`, `offering_id` (null after the offering is deleted),
  `name_snapshot`, `quantity`, `unit_price_cents`, `line_total_cents`,
  `line_state`, `modifiers`, and `notes`. Unknown or another tenant's order is
  `404`.
- `POST /api/orders/{id}/accept`, `/decline`, `/ready`, `/fulfill`, `/complete`,
  `/cancel`, `/no-show` apply one service-owned transition. An illegal
  transition is `409` with the domain message; an unknown order is `404`.
  `accept` moves `pending_owner` (or `quoted`) to `confirmed` and stamps
  `accepted_at`; `ready` may take a confirmed order through `in_progress` to
  `ready`; `no-show` is legal only from `confirmed`; `cancel` is legal from any
  non-terminal state.
- `GET /api/leads?status=&limit=` answers the lead inbox, newest first. A lead
  carries `source` (channel), `intent`, contact fields, optional
  `offering_id`, preferred window, `notes`, `status`, and `order_id`. An
  unknown status is `422`. Lead creation is a service seam in this slice; the
  agent tool lands in slice F.

**No-money rule.** No request or service argument carries `total_cents`,
`unit_price_cents`, or `line_total_cents`. `total_cents` and every line amount
come from `pricing.engine.compute_quote`, and `unit_price_cents` /
`line_total_cents` are copied from its `line_items` in the same transaction.
The order create schema is `extra="forbid"`, so a body carrying money, `state`,
or `payment_state` is `422`.

## Availability and the calendar (32, slice D)

Both routes are owner-only (`require_owner`) and run inside `tenant_context`;
RLS is the second boundary. Slots are derived, never stored: the availability
service reads `availability_rules`, `availability_exceptions`, and live holds.

- `GET /api/schedule?from=&to=` answers the calendar projection: an array of
  order summaries (the Work-list shape, including `time_mode`, `starts_at`,
  `ends_at`, and `promise_at`). `from` / `to` are ISO-8601 and default to the
  next seven days; the span is capped at 31 days. An order appears when
  `coalesce(starts_at, promise_at)` falls in the range, or when its booked
  window (`starts_at < to` and `ends_at > from`) overlaps it. Rows are sorted
  by the coalesced time and capped at 200. Cancelled, declined, and expired
  orders are absent; a no-show stays. Inputs are normalized to UTC before
  comparison, so naive bounds are read as UTC and a mixed naive/aware pair is
  compared, not rejected.
  `to` not after `from`, or a span over 31 days, is `422`.
- `POST /api/availability/exceptions` is owner-only JSON:
  `{pool_id, starts_at, ends_at, kind, note?}` with `kind` in
  `{"blocked", "extra"}`. It writes one absolute interval on a pool the tenant
  owns and answers `201` with the created record. An unknown or another
  tenant's pool is `404`; `kind` outside the closed set, or `starts_at` not
  before `ends_at`, is `422`. Naive timestamps are treated as UTC. This is the
  only availability write in the slice; availability reads are a service seam
  the chat tools use in slice F, with no HTTP route of their own.

## Payments (32, slice E)

Owner routes use `require_owner` and run inside `tenant_context`; RLS is the
second boundary. The public read resolves the tenant by slug and then reads the
one row as the customer role.

- `GET /api/payments?state=` answers the ledger, newest first, capped at 200.
  Each row carries the payment fields plus `order_ref`, so the Money screen can
  name the order without a second request. `state` is checked against the
  table's closed set; an unknown value is `422`.
- `POST /api/payments/{id}/mark-paid` settles one row idempotently. A paid or
  refunded row is returned unchanged; an unknown or another tenant's payment is
  `404`.
- `POST /api/payments/{id}/refund` is an addition to the spec's API list: the
  slice explicitly delivers refunds, and the owner needs a row-level action for
  them. The JSON body is optional `{amount_cents}`; the service defaults to the
  full remaining amount and caps it at what is left on the payment and on the
  order. Only a paid, non-refund row can be refunded. Nothing refundable is
  `409`, as is an unpaid row; an unknown row is `404`. The response is the new
  `refund` row.
- `POST /api/orders/{id}/mark-paid` is the owner's "I collected the money"
  action. It settles every `due` or `processing` row for the order in one
  transaction; an order with no ledger rows gets one `full` paid row for its
  total. It is idempotent and returns the full order detail. An unknown or
  another tenant's order is `404`.
- `GET /api/orders/{id}` now carries `payments`, the ledger rows for the order
  (default `[]`); the summary list shape is unchanged.
- `GET /api/public/tenant/{slug}/payment/{payment_id}` is the public pay page's
  only read. It returns exactly business name, slug, order reference, kind,
  amount, currency, state, and paid time. An unknown slug, an unknown payment,
  or a payment belonging to another tenant is `404`. No card data is returned.
  The token is the payment id for now; a signed token replaces it when provider
  payment links arrive.

The ledger carries no card data and no route accepts a caller-computed total:
the payment rows are written from the order total, and a refund only names an
optional amount that the service caps.
