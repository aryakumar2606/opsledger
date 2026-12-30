# Architecture and API

The browser sends chat turns and explicit approval decisions to Flask. Pydantic validates JSON before the handler opens a write transaction. The agent uses deterministic intent rules and keyword retrieval. Policy answers quote selected sections directly. Order-specific eligibility uses verified database facts and fixed precedence rules, then cites the applicable sections.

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
| `conversations` | Current verified order and recorded reason per browser session |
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

The deployed demo uses conditional keywords, exact source excerpts and synthetic operations. It has no model provider, vector index or external ticket delivery. Unusual paraphrases can require a human handoff. Public visitors share the synthetic ledger, and the session identifier is not customer authentication. A real deployment needs authenticated account access, abuse controls, retention rules and durable integrations. The trace exposes only cited policies, operation states and timing. It omits customer notes, session IDs and approval keys.
