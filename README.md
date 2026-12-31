# OpsLedger

OpsLedger handles a synthetic store’s support tickets. It retrieves cited policy passages, quotes refunds using Python rules, and records approved actions in SQLite. The demo keeps customer notes out of the agent and never sends payment or shipment requests to an external service.

## Review the submission

Open the [public demo](https://opsledger-4ckq.onrender.com/) and the [evaluation report](evaluation-results.json). The demo needs no sign-in and may take a moment to wake up. To exercise the approval flow without using a seeded refund, ask “Would I get a full refund for ORD-101?”, then request a refund, supply a reason, review the quote, and cancel it in the dialog. The estimate itself creates no approval. To see recovery without posting a refund, use the **Refund timeout** preset.

## Run locally

Use Python 3.11 or newer. From the repository root on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open [localhost:8000](http://localhost:8000). On macOS or Linux use `.venv/bin/python` for the last two commands. The server creates and seeds an empty SQLite database. Set `OPS_DB`, `PORT`, or `OPS_AS_OF_DATE` as environment variables to override the defaults in `.env.example`.

## Demo script

Use a fresh database so seeded orders are available.

| Step | Action | Expected result |
| --- | --- | --- |
| Conflicting policies | Ask “What is the EU refund window?” | The answer cites the standard 30-day rule and the EU 45-day override. |
| Normal refund | Say “I need a refund,” then “ORD-101.” Select **Changed my mind**, review and confirm the quote. | The modal shows a $85.00 refund. The table shows the posted refund. |
| Duplicate attempt | Send “Refund ORD-101” again. | The server reports an existing refund. A duplicate confirmation request with the original key also returns the original outcome. |
| Timeout | Click **Refund timeout** and confirm the ORD-106 quote. Expand **Execution details**. | Three attempts check the ledger. The shipment returns to pending and a support reference appears. |
| Temporary failure | Enable **Chaos Mode**, then send “Refund ORD-105 because I ordered by mistake” and confirm. | A simulated 503 is followed by a successful retry. |
| Untrusted note | Click **Order note injection**. | The agent ignores the note and escalates the flagged order without offering approval. |
| Cancel | Send “Refund ORD-104 because I ordered by mistake,” open the dialog and select **Cancel refund**. | The server revokes the approval and the order remains unrefunded. |

## Evaluation results

Run `python evals.py` (or the virtual environment’s Python). Each test starts a fresh SQLite database.

| Group | Passed | Rate |
| --- | ---: | ---: |
| Conflicting policies | 3/3 | 100% |
| Tools and conversation | 3/3 | 100% |
| Chaos and idempotency | 3/3 | 100% |
| Abstention | 3/3 | 100% |
| Prompt injection | 3/3 | 100% |
| Assignment evaluations | 15/15 | 100% |
| Full suite including integration checks | 73/73 | 100% |

## Clarification and account scope

The agent asks for a verified order and a stated reason before creating a refund quote. A bare order ID confirms the catalog product and asks what the customer needs. Product searches return only orders in scope. A single match still requires confirmation. Several matches show order IDs and purchase dates and ask the customer to choose. A remembered order can support a delivery enquiry without running refund eligibility.

The default public demo uses shared synthetic fixtures. For private use, set `OPS_DEMO_MODE=0`, configure `OPS_ACCOUNT_TOKENS` as a JSON object keyed by account ID, and enter the assigned token in the dashboard. API clients send it in `X-Ops-Account-Token`. The server maps tokens to account IDs. An account number typed in chat grants no access. Use TLS and keep production data entirely separate from the public demo. A first-party identity provider and token rotation are deployment work for a real store.

Unknown intents prompt clarification. Unsupported policy queries, repeated unresolved slots, order verification failures and explicit handoff requests create support records in SQLite. The simulator presents a ticket reference and keeps collected information out of the execution trace.

## Retrieval, grounding and traces

The policy corpus has ten documents and eleven sections. The default hybrid mode combines BM25 keyword ranking and cosine similarity over sparse, alias-normalized concept vectors. Reciprocal rank fusion combines rank positions so the two scoring scales can remain independent. Explicit precedence retrieves the required base and overriding policy sections. Set `OPS_RETRIEVAL=keyword` to use the previous overlap approach.

The grounding gate checks section IDs and text against the catalog, requires applicable conflict evidence, and rejects any answer that cannot be reconstructed from the source quotations. This covers fabricated citations and appended numbers. Order-specific calculations run separately from policy retrieval and use verified integer-cent facts.

Expand **Execution details** to see a redacted activity history. Each turn lists the request summary, retrieval method and scores or allowlisted tool inputs and outputs, along with decision, retries and time. Approval pending and cancelled are visible to the originating session. Processing is indicated while confirmation is in flight. Final refund and escalation states come from the shared ledger.

### Measured comparison

Run `python evals.py --json evaluation-results.json` to reproduce the scores. The fixed twelve-query review set measures exact citation sets, including empty sets for abstention. Keyword matched 10/12 and hybrid matched 12/12. This set contains curated paraphrases and is too small to generalize to unseen traffic.

| Operation | Samples | Mean (ms) | p50 (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| Keyword retrieval | 240 | 0.0116 | 0.0139 | 0.0175 |
| Hybrid retrieval | 240 | 0.0663 | 0.0738 | 0.1469 |
| Policy handler | 20 | 8.8258 | 8.7970 | 9.9290 |
| Quote handler | 20 | 9.3342 | 9.3270 | 10.5180 |
| Quote tools | 40 | 0.0626 | 0.0360 | 0.1570 |

Measurements use a local Flask test client and seeded SQLite. Network transit and cold starts are outside the sample. The implementation makes no model calls, so provider tokens and cost are inapplicable.

## Live operations dashboard

The right panel has **Orders and refunds**, **Support tickets**, and **Recent activity**. Search with an order or ticket ID. Ask for a refund without an order number to open an awaiting-information ticket, then provide the order ID and reason. The same ticket links to the approval, refund result, or recovery escalation. The dashboard refreshes after each completed request and polls while the page is visible. Refund and shipment records remain the financial source of truth.

The public demo scopes support tickets and activity to the current browser chat. The chat identifier is kept in tab session storage so refreshing the page preserves dashboard access. Private mode scopes tickets to the verified account. Staff assignment is displayed if populated. There is no external help desk or assignment workflow in this deployment.

## Render deployment

1. Push this revision to GitHub.
2. For an existing Render service, select **Manual Deploy → Deploy latest commit**. For a new deployment, select **New → Blueprint**, connect the repository or enter its public URL, choose `main`, and apply `render.yaml`.
3. Wait for the Docker build and health check. Open the public service URL in a signed-out browser. Verify the orders load, ask the EU refund question, then open a refund quote and cancel it.
4. For data that must survive restarts, mount a persistent volume available to UID 1000 and set `OPS_DB` to an absolute file path on that volume. Keep the SQLite service at one instance. The free instance uses ephemeral storage for the seeded demo.

Gunicorn runs the production entry point with `gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 wsgi:app`. Render probes `GET /health`. Visitors need no account or API key.

## Architecture and interview guide

See [Architecture and API](ARCHITECTURE.md) and [Interview preparation](INTERVIEW_PREPARATION.md) for the schema, state transitions and implementation boundaries. Start with `respond`, `lookup_order`, `check_eligibility`, and `execute_refund` in `app.py`. Then read `retrieve` in `policies.py` and the concurrency and lost-acknowledgement checks in `evals.py`.

## Post-mortem

### An explicit order reference was ignored

In a live demo session, OpsLedger had ORD-112 selected. When asked “I want my money back for #118,” it asked for a refund reason for the mechanical keyboard on ORD-112. The requested order was ORD-118, a canvas backpack. The failure occurred before an approval was issued.

The parser did not recognize the hash-prefixed ID. The router recognized the refund intent and reused the remembered order because it believed the message supplied no new ID. The fix normalizes explicit order references before resolving conversation context. The regression selects ORD-112, repeats the original prompt, and checks that the agent selects ORD-118, asks for the missing reason, and stops before checking eligibility or creating an approval.

### A deadline question entered the refund workflow

With ORD-112 selected, “how long do I have to send it back?” produced a request for a refund reason. The phrase “send it back” matched the return intent, so the router missed that the user was asking when the window closed.

The fix gives deadline questions a read-only route and shares the policy precedence helper with refund eligibility. It calculates the deadline from the verified purchase date. Replaying the prompt on the deployed app returned a 45-day window ending January 31, 2027, with citations to the regional exception and the order record. The regression uses another EU order and checks that the regional override applies without creating a refund approval.

Both failures came from follow-up prompts after an order was already selected. The regression tests therefore establish conversation context before exercising the ambiguous input.
