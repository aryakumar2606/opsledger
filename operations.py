"""Persist support-case state and serve account-scoped dashboard projections."""
from datetime import UTC, datetime
import sqlite3
from uuid import uuid4


def migrate(db: sqlite3.Connection) -> None:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS support_cases(
        id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
        account_id INTEGER REFERENCES accounts(id), order_id TEXT REFERENCES orders(id),
        summary TEXT NOT NULL, category TEXT NOT NULL, status TEXT NOT NULL,
        escalation_reason TEXT, assigned_employee TEXT,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS support_cases_scope ON support_cases(session_id, account_id, order_id);
    CREATE TABLE IF NOT EXISTS approval_cases(
        approval_key TEXT PRIMARY KEY REFERENCES approvals(key),
        ticket_id TEXT NOT NULL REFERENCES support_cases(id)
    );
    CREATE TABLE IF NOT EXISTS workflow_events(
        id INTEGER PRIMARY KEY, ticket_id TEXT REFERENCES support_cases(id),
        session_id TEXT NOT NULL, account_id INTEGER REFERENCES accounts(id),
        order_id TEXT REFERENCES orders(id), kind TEXT NOT NULL, detail TEXT NOT NULL,
        transaction_id TEXT, created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS workflow_orders ON workflow_events(order_id, id);
    """)


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def ticket_id() -> str:
    return f"SUP-{uuid4().hex[:12].upper()}"


def event(db, session_id, account_id, order_id, kind, detail, *, case=None, transaction=None):
    db.execute("""INSERT INTO workflow_events(ticket_id,session_id,account_id,order_id,kind,detail,transaction_id,created_at)
                  VALUES (?,?,?,?,?,?,?,?)""",
               (case, session_id, account_id, order_id, kind, detail, transaction, now()))


def sync_case(db, case, session_id, account_id, order_id, summary, category, status, reason=None):
    existing = db.execute("SELECT * FROM support_cases WHERE id=? AND session_id=?", (case, session_id)).fetchone()
    timestamp = now()
    values = (account_id, order_id, summary, category, status, reason)
    if existing is None:
        db.execute("""INSERT INTO support_cases(id,session_id,account_id,order_id,summary,category,status,
                      escalation_reason,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                   (case, session_id, *values, timestamp, timestamp))
        kind = "Ticket created"
    elif values != tuple(existing[key] for key in ("account_id", "order_id", "summary", "category", "status", "escalation_reason")):
        db.execute("""UPDATE support_cases SET account_id=?,order_id=?,summary=?,category=?,status=?,
                      escalation_reason=?,updated_at=? WHERE id=?""", (*values, timestamp, case))
        kind = "Ticket updated"
    else:
        return
    event(db, session_id, account_id, order_id, kind, status, case=case)


def resolve_approval_case(db, key, status, detail, *, order_id=None):
    row = db.execute("""SELECT c.* FROM support_cases c JOIN approval_cases ac
                        ON ac.ticket_id=c.id WHERE ac.approval_key=?""", (key,)).fetchone()
    if not row:
        return
    if detail == "Refund attempt failed" and db.execute(
        "SELECT 1 FROM workflow_events WHERE ticket_id=? AND kind=? ORDER BY id DESC LIMIT 1",
        (row["id"], detail),
    ).fetchone():
        return
    transaction = None
    if status == "Resolved" and order_id:
        # Independent public reference so the approval bearer is never returned by the dashboard.
        transaction = f"REF-{uuid4().hex[:12].upper()}"
    sync_case(db, row["id"], row["session_id"], row["account_id"], row["order_id"], row["summary"],
              row["category"], status, "refund_timeout" if status == "Escalated" else None)
    event(db, row["session_id"], row["account_id"], row["order_id"], detail, status,
          case=row["id"], transaction=transaction)


def dashboard_rows(db, session_id, account):
    # In the public fixture deployment, support text is visible only in its originating chat.
    if account == 0:
        scope, parameters = "session_id=? AND account_id IS NULL", (session_id,)
    else:
        scope, parameters = "account_id=?", (account,)
    tickets = db.execute(f"""SELECT id,order_id,COALESCE(account_id,
                             (SELECT o.account_id FROM orders o WHERE o.id=support_cases.order_id)) AS account_id,
                             summary,category,status,escalation_reason,assigned_employee,
                             created_at,updated_at FROM support_cases WHERE {scope}
                             ORDER BY updated_at DESC,rowid DESC LIMIT 200""", parameters).fetchall()
    activity = db.execute(f"""SELECT ticket_id,order_id,kind,detail,transaction_id,created_at
                            FROM workflow_events WHERE {scope} ORDER BY id DESC LIMIT 100""", parameters).fetchall()
    return {"tickets": [dict(row) for row in tickets], "activity": [dict(row) for row in activity],
            "synchronized_at": now()}
