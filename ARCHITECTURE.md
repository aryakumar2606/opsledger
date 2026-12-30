# Architecture and API

The browser sends chat turns and explicit approval decisions to Flask. Pydantic validates JSON before the handler opens a write transaction. The agent uses deterministic intent rules and hybrid retrieval. Policy answers quote selected sections directly. Order-specific eligibility uses verified database facts and fixed precedence rules, then cites the applicable sections.

## Refund flow

1. `respond` resolves the order from the current message or its server-side conversation record. It replaces earlier pending quotes when the conversation changes.
2. `lookup_order` joins order and account facts. The projection exposes a note-presence flag. The notes themselves stay in SQLite.
3. `check_eligibility` denies duplicate refunds and flagged orders. It applies the dated defective-goods override, the EU window, and the Enterprise fee waiver. Money is calculated in integer cents. A customer’s claimed reason cannot change the verified defect flag.
4. An eligible quote creates an expiring approval bound to the browser’s opaque session identifier. Confirmation starts a write transaction using SQLite’s `BEGIN IMMEDIATE`, reloads the approval, and independently checks eligibility, amount and order.
5. The executor cancels a pending shipment and writes the refund through a savepoint. The simulated backend handles up to three attempts with 50 ms and 100 ms backoff. A timeout triggers a ledger lookup by idempotency key before the next attempt.
6. A known unposted refund rolls back the shipment change, records the event history and opens a support record. A posted refund is returned as successful even if its simulated acknowledgement was lost.

SQLite commits the refund and shipment state together. The external-payment version would need an authoritative provider status endpoint and a reconciliation queue for cases where the provider cannot confirm either outcome. A missing local row alone would be insufficient in that version.

## Data model

| Table | Purpose and invariants |
| --- | --- |
| `accounts` | Synthetic account identity, tier and region |
| `orders` | Account foreign key, product, purchase date, paid cents, verified defect, fraud flag and untrusted notes |
| `shipments` | One shipment per order |
| `refunds` | Order ID primary key and unique idempotency key |
| `clarification_state` | Intent, verified order, account scope, product, issue, reason, missing slots, candidate IDs, pending approval and escalation per session |
| `escalation_details` | Structured issue, collected slots, reason and workflow status keyed by support ticket |
| `approvals` | Quote key, session, order, amount, chaos setting, expiry and lifecycle status |
| `refund_events` | Timeline keyed by approval, indexed for replay |
| `escalations` | Support references for unresolved cases with at most one timeout escalation per approval |

Approval states are pending, superseded, cancelled, complete and failed. Expiration is enforced on confirmation. Existing databases add new tables and indexes during initialization.

## API

Send JSON for writes. The UI generates an opaque random session ID. Treat it and approval keys as bearer values for the synthetic demo.

| Endpoint | Input | Result |
| --- | --- | --- |
| `GET /` | — | Chat, approval dialog and operations table |
| `GET /health` | — | Database liveness |
| `GET /api/orders` | — | Synthetic order, shipment and refund projection |
| `POST /api/chat` | `message`, `session`, optional `chaos` | Answer, remembered order, optional evidence or approval |
| `POST /api/confirm` | `session`, `key` | Success, invalid or escalated, plus events and elapsed time |
| `POST /api/cancel` | `session`, `key` | Cancelled or invalid |

Bad input returns 400. A database error returns 503 and asks the browser to replay the original approval key. Domain outcomes are in the JSON status. Multiple requests for the same approval serialize and replay the stored outcome. Separate valid approvals for the same order can race, but only one can commit.

## Boundaries

The demo uses conditional keywords, sparse concept vectors, exact source excerpts and simulated operations. It loads the index in process and requires no model provider or external ticket delivery. Unusual paraphrases can require a human handoff. Public visitors share the synthetic ledger, and the session identifier is not customer authentication. A real deployment needs authenticated account access, abuse controls, retention rules and durable integrations. The trace exposes only cited policies, operation states and timing. It omits customer notes, session IDs and approval keys.


## Retrieval and trace

`policies.py` ranks sections with BM25 and cosine over sparse concept vectors. RRF merges rankings. Explicit precedence supplies the ordered base and override bundle. `grounding.py` validates canonical chunk IDs and text, conflict coverage and the exact output string. The deterministic transaction path uses verified facts separately.

Chat and confirmation responses include structured trace records with a request summary, source chunks, retrieval scores, selected tool inputs and outputs, events and elapsed milliseconds as applicable. The browser retains recent results in its current page. The database stores refund operation events and support records. The table exposes pending and cancelled state for the requesting session through the `X-Ops-Session` header. Processing is a browser state while the transaction is in flight. A storage error rolls back and returns a retryable 503. The shared table displays escalated outcomes after commit.


## Clarification workflow

`clarification.py` classifies intents and extracts explicit issue details. The application matches catalog terms, verifies account scope, and persists a `Conversation` record. A product match is a candidate until the user confirms it. Approval creation runs only after intent, order and reason are available. Intent changes supersede pending quotes. Confirmation and cancellation independently recheck order access. A policy-only turn uses the grounding path. Shipping status is read-only, and replacement, missing-shipment, order cancellation and order-specific warranty requests create support tickets.

Private mode maps a bearer credential from server configuration to a specific account. Product search, order lookup, the table and approval routes all enforce the account filter. The public demo mode is reserved for the seeded shared fixture catalog. Existing databases add clarification and ticket-detail tables during initialization, with previous chat context left unused.


## Operations dashboard

`operations.py` adds `support_cases`, `approval_cases`, and `workflow_events`. Case rows hold the current lifecycle state and reference the verified order when known. The approval-to-case table keeps transaction keys out of public projections. Workflow events record case changes, approval actions, reconciliation, and public transaction references. Quote creation and refund events commit with the existing SQLite transactions. An atomic storage failure rolls back the financial change and attempts to record a separate failure event; a transport timeout leaves the outcome unknown until a committed result is observed or the same approval is retried.

`GET /api/dashboard` returns scoped tickets and recent activity. `GET /api/orders` provides current shipment and refund state plus applicable proposals and case references. The Jinja dashboard fetches both endpoints after mutations and every 12 seconds while visible. The in-flight Processing badge is a browser indicator. Committed outcomes come from SQLite. Older database rows without workflow timestamps display an empty update timestamp until an operation is recorded.
