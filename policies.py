# Each entry is an independently searchable operational document.
POLICIES = {
    "Refund Policy §1": (
        "return refund window deadline standard",
        "Standard returns are eligible within 30 days of purchase, measured in calendar days."
    ),
    "Refund Policy §2": (
        "restocking fee refund amount standard",
        "A 15% restocking fee applies to nondefective returns after day 14."
    ),
    "Defective Goods Addendum §1": (
        "defect defective broken restocking fee refund window",
        "Effective December 1, 2026, defective-item returns qualify through day 60 and incur no restocking fee. This supersedes Refund Policy §§1–2 for covered purchases."
    ),
    "Account Tier Rules §1": (
        "enterprise tier restocking fee refund",
        "Enterprise accounts pay no restocking fee. This exception overrides Refund Policy §2."
    ),
    "Regional Exceptions §1": (
        "eu european region window refund",
        "EU accounts have a minimum 45-day return window. This exception overrides shorter windows in Refund Policy §1."
    ),
    "Shipping and SLA §1": (
        "shipping shipment delivery dispatch sla",
        "Standard orders are dispatched within two business days of purchase."
    ),
    "Fraud Escalation §1": (
        "fraud suspicious risk escalation",
        "Orders flagged for review require manual fraud clearance before a refund."
    ),
    "Warranty §1": (
        "warranty repair replacement",
        "Warranty repair and replacement requests go to the warranty desk."
    ),
    "Refund Operations §1": (
        "duplicate second twice already refunded refund",
        "Only one refund may be issued per order. Every refund requires confirmation."
    ),
    "Shipment Cancellation §1": (
        "cancel cancellation pending shipment",
        "A pending shipment is cancelled when its refund completes. If the refund fails, restore the shipment to pending."
    ),
    "Support Escalation §1": (
        "unknown escalation escalate agent human",
        "Escalate unsupported questions or unresolved execution failures to human support."
    ),
}

import re


def search(question: str) -> list[str]:
    words = set(re.findall(r"[a-z]+", question.lower()))
    scores = {
        citation: len(words.intersection(keywords.split()))
        for citation, (keywords, _) in POLICIES.items()
    }
    best = max(scores.values())
    if best < 2 and not words.intersection({"warranty", "sla", "fraud"}):
        return []
    return [f"{POLICIES[key][1]} [{key}]" for key, score in scores.items()
            if score == best and score > 0]
