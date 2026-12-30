import re
from dataclasses import dataclass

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
        "For purchases on or after December 1, 2026, defective-item returns qualify through day 60 and incur no restocking fee. This supersedes Refund Policy §§1–2 for covered purchases."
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


@dataclass(frozen=True)
class Evidence:
    citation: str
    text: str
    score: int

    @property
    def quote(self) -> str:
        return f"{self.text} [{self.citation}]"


def retrieve(question: str) -> list[Evidence]:
    words = set(re.findall(r"[a-z]+", question.lower()))
    if words & {"bitcoin", "currency", "currencies", "gift", "coupon", "coupons",
                "paypal", "hours", "weekends", "international", "tax", "taxes"}:
        return []
    # For conflicting rules, include the base section and the applicable override.
    base_window, base_fee = "Refund Policy §1", "Refund Policy §2"
    window = words & {"window", "deadline", "days", "long", "late"}
    fee = words & {"restocking", "fee", "fees"}
    matches = []
    if words & {"defect", "defective", "broken"} and (window or fee or words & {"refund", "return"}):
        matches = [base_window, base_fee, "Defective Goods Addendum §1"]
    elif "enterprise" in words and fee:
        matches = [base_fee, "Account Tier Rules §1"]
    elif words & {"eu", "european"} and (window or words & {"refund", "return"}):
        matches = [base_window, "Regional Exceptions §1"]
    scores = {key: len(words.intersection(keywords.split())) for key, (keywords, _) in POLICIES.items()}
    if not matches:
        best = max(scores.values())
        if best < 2 and not words.intersection({"warranty", "sla", "fraud"}):
            return []
        matches = [key for key, score in scores.items() if score == best and score > 0]
    return [Evidence(key, POLICIES[key][1], scores[key]) for key in matches]
