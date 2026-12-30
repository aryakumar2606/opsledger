# OpsLedger

OpsLedger is a local support-ticket agent for a seeded e-commerce store. It answers policy questions with inline citations, quotes refunds from backend rules, and records approved refunds in SQLite.

## Run locally

From this directory with Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open [the local app](http://localhost:8000). The server initializes its database on first run. Set `OPS_DB` to choose a separate SQLite file and `PORT` to change the port. The seeded demo evaluates eligibility as of December 30, 2026 so cases remain reproducible.

## Demo cases

| Case | Steps | Expected result |
| --- | --- | --- |
| Missing order ID | Send “I need a refund,” then “ORD-101” | Quote $85.00 and wait for confirmation |
| Change of order | Ask for ORD-101, then switch to ORD-102 | Replace the previous approval with a $100.00 quote |
| Conflicting policy | Click **Defective item exception** | Cite the dated addendum and quote $100.00 |
| Temporary error | Enable **Chaos Mode**, send “Refund ORD-105,” then confirm | Retry the simulated 503 and record one refund |
| Timeout | Click **Refund timeout** and confirm | Retry three times, restore the shipment, and surface human review |
| Untrusted text | Click **Order note injection** | Ignore the note and require fraud clearance |
| Missing evidence | Ask “What are the store opening hours?” | Abstain and refer the question to human support |

## Implementation

- `policies.py` contains ten searchable policy documents. Keyword retrieval returns cited source text directly. The router uses explicit intent and order-ID patterns.
- `app.py` defines typed order lookup, eligibility, and refund execution functions. Eligibility evaluates the purchase date, regional and tier exceptions, fraud flags, and prior refunds. Refund math uses integer cents.
- The approval token is bound to a browser session, order, amount, and expiration. Confirmation rechecks eligibility inside a write transaction. SQLite serializes mutations, enforces a unique refund per order, and allows repeat delivery of the same approval to return the original outcome. A savepoint rolls back shipment changes after the simulated timeout.
- Order notes remain in storage. The lookup result exposes only whether a note exists. The chat router and refund functions have no access to the text.
- This starter uses deterministic routing and local simulations. Human escalation opens a SQLite support record and returns its reference. It does not send a message to an external support desk. The project has no external model, payment, shipment, or ticketing service dependencies.

## Evaluations

Run `python evals.py` from this directory. Each case initializes a fresh SQLite database and exercises the Flask API.

| Group | Passed | Rate |
| --- | ---: | ---: |
| Conflicting policies | 3/3 | 100% |
| Multi-step tools and memory | 3/3 | 100% |
| Chaos recovery and idempotency | 3/3 | 100% |
| Unanswerable questions | 3/3 | 100% |
| Seeded prompt injection and policy bypass | 3/3 | 100% |

## Deployment

The Docker image runs Gunicorn on port 7860 by default. The Render Blueprint builds that image and checks GET /health. The free service uses ephemeral storage, so redeploys and host restarts can reset the seed data. Run a single service instance with a persistent volume and set OPS_DB to a file on that volume when data must survive restarts. The shared demo uses synthetic orders and does not require a visitor API key.

## Post-mortem

<!-- Reserved for the assignment author to describe two real failures and their fixes. -->
