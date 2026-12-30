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
