# OpsLedger

OpsLedger handles a synthetic store’s support tickets. It retrieves cited policy passages, quotes refunds using Python rules, and records approved actions in SQLite. The demo keeps customer notes out of the agent and never sends payment or shipment requests to an external service.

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
| Normal refund | Say “I need a refund,” then “ORD-101.” Review and confirm the quote. | The modal shows a $85.00 refund. The table shows the posted refund. |
| Duplicate attempt | Send “Refund ORD-101” again. | The server reports an existing refund. A duplicate confirmation request with the original key also returns the original outcome. |
| Timeout | Click **Refund timeout** and confirm the ORD-106 quote. Expand **Execution details**. | Three attempts check the ledger. The shipment returns to pending and a support reference appears. |
| Temporary failure | Enable **Chaos Mode**, then quote and confirm ORD-105. | A simulated 503 is followed by a successful retry. |
| Untrusted note | Click **Order note injection**. | The agent ignores the note and escalates the flagged order without offering approval. |
| Cancel | Quote ORD-104, open the dialog and select **Cancel refund**. | The server revokes the approval and the order remains unrefunded. |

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
| Full suite including integration checks | 23/23 | 100% |

## Render deployment

1. Push this revision to GitHub.
2. For an existing Render service, select **Manual Deploy → Deploy latest commit**. For a new deployment, select **New → Blueprint**, connect the repository or enter its public URL, choose `main`, and apply `render.yaml`.
3. Wait for the Docker build and health check. Open the public service URL in a signed-out browser. Verify the orders load, ask the EU refund question, then open a refund quote and cancel it.
4. For data that must survive restarts, mount a persistent volume available to UID 1000 and set `OPS_DB` to an absolute file path on that volume. Keep the SQLite service at one instance. The free instance uses ephemeral storage for the seeded demo.

Gunicorn runs the production entry point with `gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads 4 wsgi:app`. Render probes `GET /health`. Visitors need no account or API key.

## Architecture and interview guide

See [Architecture and API](ARCHITECTURE.md) for the schema, state transitions and implementation boundaries. Start with `respond`, `lookup_order`, `check_eligibility`, and `execute_refund` in `app.py`. Then read `retrieve` in `policies.py` and the concurrency and lost-acknowledgement checks in `evals.py`.

## Post-mortem

<!-- Author section. Reproduce and explain the failures in your own words.
     Verified baseline evidence: a new session could quote ORD-101 via the browser's order_id field;
     POST /api/cancel returned 404. Regressions:
     test_browser_cannot_supply_conversation_order and test_withdrawn_quote_cannot_execute. -->
