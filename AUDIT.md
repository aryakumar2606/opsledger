# Audit and implementation checklist

The baseline has a working public Flask interface, SQLite seed data, ten policy documents in eleven sections, two policy conflicts and a dated addendum, 15 evaluations, three untrusted records, two simulated failures, and a Render blueprint.

| Priority | Baseline finding | Acceptance evidence |
| --- | --- | --- |
| 1 | Browser supplied remembered order ID, and closing confirmation did not revoke the token | Server-side memory, input validation, persisted cancellation and stale-token regression checks |
| 2 | Chaos timeout had no outcome lookup, and refund attempts had no durable audit trail | Check the ledger by idempotency key after timeouts, cover a lost acknowledgement after a write, and persist operation events |
| 3 | Broad keyword matches could return unrelated policy snippets | Require policy-topic evidence, resolve common exception queries, and cite selected sections verbatim |
| 4 | Approval lacked product, reason and status, and the UI did not expose retries | Verify the approval, cancellation, cited chat and operation details in a browser |
| 5 | Runner did not aggregate scores, and deployment docs omitted recovery and persistence boundaries | Report five group scores, add integration checks, document endpoints, schema, demo and Render |
| 6 | Extractive responses provide exact source text but no model-based routing or vector retrieval | Keep the deterministic workflow available and expose retrieval and operation traces before considering additional providers |

## Final upgrade baseline and acceptance matrix

The checked-out stack is Flask, standard-library SQLite, Pydantic and a Jinja/JavaScript dashboard. Render serves it via Gunicorn. No FastAPI or Streamlit migration is needed to deliver the assignment.

| Requirement | Existing behavior | Final upgrade gap and acceptance gate | Source | Baseline status |
| --- | --- | --- | --- | --- |
| Policies, citations, conflicts, abstention | 10 documents, 11 sections, dated addendum, keyword exceptions and escalation | Check exception coverage and unsupported assertions with a separate validator | policies.py, app.py, evals.py | Mandatory tests covered |
| Hybrid retrieval | Exact keyword overlap | BM25 and cosine over concept vectors, RRF, labeled offline comparison | policies.py, evals.py | Open |
| Tool and refund safety | Pydantic validation, verified session state, integer cents, atomic ledger, unique order and key | Add storage-failure rollback test and expose consistent status | app.py, evals.py | Core verified |
| Chaos and compensation | Both fixed scenarios, bounded retry, post-timeout ledger lookup | Verify status and trace on replay and after rollback | app.py, evals.py | Core verified |
| Notes isolation | Three seeded records, only a notes-exist flag leaves the query | Keep notes out of trace and exercise refusal | app.py, evals.py | Core verified |
| Trace | Cited passages and refund retry text | Add scores, method, redacted tool data, timings and activity | app.py, templates/index.html | Partial |
| Evaluation | 15 assignment evaluations and eight checks | 35 total cases, JSON scores and local timing measurement | evals.py | Partial |
| Public deployment | Docker, Render and health endpoint | Rebuild latest revision and smoke-test publicly | Dockerfile, render.yaml, wsgi.py | Previous build verified |
| Interview prep | Database and API notes | Add 50 implementation-specific questions and answers | INTERVIEW_PREPARATION.md | Open |


## Verification after implementation

| Requirement | Status and evidence |
| --- | --- |
| Policies and grounding | Local 3/3 conflict cases. Rejection tests cover fabricated section, altered text, unsupported dollar amount, missing override and escalation on rejection. |
| Hybrid retrieval | Implemented BM25, sparse cosine and RRF. Fixed-set results are 10/12 for keyword and 12/12 for hybrid. |
| Transactions and statuses | Local regression suite covers strict requests, cancellation, stale quotes, two-session races, replays and a real SQLite insert failure followed by retry. |
| Chaos and note isolation | Local 3/3 chaos and 3/3 injection cases, plus lost-acknowledgement reconciliation and trace redaction. |
| Trace and UI | Structured retrieval and tools, status badges, activity and timing. Browser verification is separate from API tests. |
| Evaluation and interview prep | Local 35/35 and five perfect assignment groups. JSON report and 52 interview answers included. |
| Deployment | Docker copies the grounding module. The free Render service provides ephemeral SQLite for synthetic data. |
