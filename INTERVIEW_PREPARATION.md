# OpsLedger interview preparation

## Architecture walkthrough

Follow a policy question first. The Jinja page sends a JSON turn to Flask. Pydantic validates the shape. The router retrieves policy chunks with BM25 and sparse cosine rankings, fuses ranks, and applies explicit policy precedence. The grounding gate checks the source catalog, required exception bundle and exact answer text before display.

Then follow a refund. The server remembers the selected order. SQLite supplies order and account facts. Eligibility computes an integer-cent quote. The browser sends an explicit approval decision using the quote key. An immediate write transaction serializes confirmation, rechecks the amount, handles the shipment and refund inside a savepoint, and commits the outcome. The dashboard refreshes its projection. A trace records approved technical details without bearer values or raw notes.

## Code map

| Module | Explain this |
| --- | --- |
| app.py | Request models, routing, SQLite schema, money rules, state transitions, retries, reconciliation, trace projection |
| policies.py | Eleven chunks, keyword baseline, BM25, concept vectors, cosine similarity, RRF and precedence |
| grounding.py | Exact evidence contract and rejection of invalid or incomplete evidence |
| templates/index.html | Chat, approval, activity trace, status badges and fetch handling |
| evals.py | 15 assignment tests, 20 regression checks, exact-set retrieval comparison and timing |
| wsgi.py and Dockerfile | Initialization and Gunicorn deployment |
| ARCHITECTURE.md | Schema, API and trust boundaries |

## Technical questions and answers

### Python and web framework

1. **Why integer cents?** They make monetary arithmetic deterministic and avoid binary floating-point errors. Formatting for display happens after calculation.
2. **How is fee rounding done?** Add 50 to cents times the percentage, then divide by 100 using integer division for half-up rounding.
3. **Why frozen dataclasses?** An order, eligibility result or evidence chunk is a value snapshot. Freeze it to prevent accidental mutation during processing.
4. **Why Pydantic at the boundary?** Strict models reject wrong types, extra fields, malformed keys and unbounded messages before the handlers use the data.
5. **What does a context manager buy here?** The connection commits on success, rolls back on exceptions, and closes even when a route returns early.
6. **Why use perf_counter?** It measures elapsed time monotonically. Wall-clock time is suitable for timestamps and approval expiration.
7. **Why Flask in this repo?** The existing app and deployment already use Flask and Jinja, and the routes fit a small synchronous WSGI service.
8. **How would the same API look in FastAPI?** Annotate route parameters with the existing Pydantic models and use response models. The transaction and retrieval logic would stay independent of the framework.
9. **What's the concurrency difference between FastAPI and this Flask app?** Flask here runs synchronous WSGI handlers on Gunicorn threads. FastAPI is ASGI and can support async I/O. Async handlers still need a deliberate strategy for blocking SQLite operations.
10. **What does wsgi.py do?** It exposes the Flask callable and initializes the schema and seed before Gunicorn serves requests.

### SQL and transactions

11. **What tables are central?** Orders, accounts and shipments supply facts. Approvals bind quotes. Refunds record results. Conversations hold order context. Refund events and escalations retain operational evidence.
12. **Why begin immediately?** It takes the SQLite write reservation before checking and inserting a refund, so two write paths cannot both act on the same stale read.
13. **What if two sessions approve one order?** The second rechecks eligibility after the first commit. The refund table also enforces uniqueness by order ID.
14. **Why make the idempotency key unique too?** It gives a stable operation identity for replay and prevents two ledger rows from claiming the same approval.
15. **What is a savepoint doing?** It allows shipment and simulated refund changes to roll back while the outer transaction records escalation and audit events.
16. **What happens to a write if audit storage fails?** The enclosing transaction rolls back. The client receives a database error and can replay the same approval.
17. **Why bind SQL parameters?** They keep input values separate from SQL syntax.
18. **How do you avoid exposing raw notes?** The order projection computes a boolean indicating whether notes exist and omits their contents.
19. **What happens to data after a Render restart?** The free demo can lose its local file. Durable use requires a mounted volume and one SQLite instance, or a migration to managed PostgreSQL.
20. **How would you scale beyond one writer?** Move to a shared database, use unique constraints and row-level concurrency controls, and put external payment work in a reconciliation queue.

### Retrieval and grounding

21. **What is a chunk?** One named section with a stable ID, keyword metadata and exact source text.
22. **Why retain the keyword baseline?** It makes the value and cost of the hybrid path measurable on the same inputs.
23. **What does BM25 add?** It weights rarer terms and adjusts term frequency for document length.
24. **What is the vector representation?** A sparse counter over canonical policy concepts. Handwritten aliases make terms such as parcels and shipment comparable.
25. **Why cosine similarity?** It compares direction after normalizing magnitudes, so repeated or longer terms do not directly dominate the dot product.
26. **Why RRF?** BM25 and cosine scores use different scales. RRF combines their ranks without assuming the raw scores are comparable.
27. **What does an RRF score mean?** A rank-based relevance signal. It is not calibrated confidence or a probability that a policy applies.
28. **How are conflicts resolved?** Explicit rules require the base policy plus the dated or scoped override. Integer-cent eligibility independently applies the same policy precedence to verified order facts.
29. **What is the grounding contract?** Every answer must be exactly reconstructible from retrieved catalog chunks, including citations and any required override.
30. **How are made-up numbers blocked?** Adding or editing a number changes the exact output or source text, so validation rejects it.
31. **Can a real citation still be rejected?** Yes. A reference can exist but be absent from retrieved evidence, edited, or missing a required override.
32. **What happens when grounding fails?** The route abstains and records a support reference.
33. **Does this use a hosted LLM?** No. Its chat path is extractive and deterministic. It has no provider requests, recorded token usage or API charges.
34. **Where could a model fit?** Upstream in intent classification or retrieval reranking. Keep its output constrained and preserve the current grounding and authorization boundaries.

### Agents, reliability and security

35. **Which tools matter in an interview?** Order lookup, eligibility, refund execution and cancellation. Explain which accept identifiers and which can change data.
36. **What makes approval authoritative?** The server binds the key to a session, order, quoted amount and expiry, then independently verifies current facts.
37. **Can the browser change a refund amount?** The confirmation schema only accepts session and key. The server recalculates from the order.
38. **What if cancellation races confirmation?** Both use an immediate transaction. If cancellation wins, execution is rejected. A completed refund cannot be revoked by cancelling the quote.
39. **Why is a timeout ambiguous?** A provider may complete a payment before the acknowledgement is delivered.
40. **How is ambiguity resolved here?** The simulator checks the authoritative local ledger by key before retrying. A real provider needs its own definitive status lookup.
41. **What is the scope of Chaos Mode?** ORD-105 simulates a retryable 503. ORD-106 simulates a timeout after tentative shipment cancellation.
42. **How are retries bounded?** Three attempts with 50 ms and 100 ms delays between them. There is no autonomous agent loop.
43. **What prevents a partial refund or shipment change?** The local database transaction and savepoint, with escalation committed separately inside the outer transaction.
44. **How does the app handle a seeded injection?** It never passes the note text into routing, retrieval or execution. Eligibility ignores it and uses trusted order fields.
45. **What does the trace redact?** Session and approval values, raw customer messages, customer notes and identities. It shows a request summary and synthetic order facts.
46. **Is the session an authenticated customer?** No. It is an opaque demo handle. A real service needs authentication, order-level authorization, retention and abuse controls.

### Evaluation and trade-offs

47. **How are the original 15 cases organized?** Three each for conflicts, tools and conversation, chaos and idempotency, abstention, and injection.
48. **How does the database failure test work?** A temporary SQLite trigger aborts the actual refund insert after shipment cancellation. Tests inspect real rows and retry after removing the fault.
49. **How does the lost-acknowledgement test differ?** It writes the payment in the actual database and then raises a timeout, verifying one attempt and exactly one ledger row.
50. **What does retrieval accuracy measure?** Exact citation-set matches on twelve curated queries. Missing and extra citations both fail a case.
51. **What do the latency measurements cover?** In-process retrieval and Flask handler timings on local synthetic data, excluding internet transit and Render cold starts.
52. **What is the strongest next improvement?** Use a larger held-out corpus, authenticated per-account access, durable payment reconciliation, and production traffic monitoring before deploying real funds.
