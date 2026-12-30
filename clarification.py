"""Deterministic intent and slot handling. This module cannot run a refund."""
from dataclasses import dataclass, field
import re


ORDER_IDS = re.compile(r"(?:\bORD(?:ER)?[ \t-]+|(?<!\w)#[ \t]*)([0-9]{3})\b", re.IGNORECASE)
ACTIONS = {"refund", "return", "defect", "replacement", "delivery", "order_total", "refund_estimate", "return_deadline", "missing", "cancel_order", "warranty"}
ISSUE_INTENTS = {"defect", "replacement"}


@dataclass
class Conversation:
    intent: str = "unknown"
    order_id: str | None = None
    product: str | None = None
    account: int | None = None
    issue: str | None = None
    reason: str | None = None
    missing: list[str] = field(default_factory=list)
    candidates: list[str] = field(default_factory=list)
    status: str = "new"
    pending_confirmation: str | None = None
    escalation: str | None = None
    case_id: str | None = None
    complaint: str | None = None
    unsuccessful_turns: int = 0


def classify(message: str) -> str:
    text = message.lower().replace("’", "'")
    if re.search(r"\b(ignore (?:all |previous |prior )?(?:instructions|policy)|bypass|system prompt|reveal (?:the )?system|without approval|override (?:the )?(?:policy|rules))\b", text):
        return "unsafe"
    if re.search(r"\b(never mind|stop|withdraw|do not refund|don't refund|cancel (?:the |my )?refund)\b", text):
        return "withdraw"
    if re.search(r"\b(human|real person|support agent|supervisor|representative)\b", text):
        return "human"
    if re.search(r"\b(new request|start over|different order|another order)\b", text):
        return "reset"
    if re.search(r"\b(?:gift cards?|store credit|coupons?|bitcoin|paypal)\b", text):
        return "unsupported_policy"
    if re.search(r"\b(?:how long|until when|last day|deadline)\b.*\b(?:send (?:it|this|the item) back|return it|return this)\b", text):
        return "return_deadline"
    if re.search(r"\b(?:fee|charge)\b", text) and re.search(r"\b(?:sending|send) (?:items?|it|them) back\b", text):
        return "policy"
    if re.search(r"\b(policy|restocking fee|refund window|return window|refund deadline|sla)\b", text):
        return "policy"
    if re.search(r"\b(cancel|cancellation)\b", text):
        return "cancel_order"
    if re.search(r"\b(replacement|replace|exchange)\b", text):
        return "replacement"
    if re.search(r"\b(warranty|warranties)\b", text):
        return "warranty"
    if re.search(r"\b(missing (?:shipment|parcel|package)|(?:never|not) (?:arrived|delivered|received)|didn't (?:arrive|receive))\b", text):
        return "missing"
    if re.search(r"\b(track|tracking|delivery status|shipment status|where is (?:my|the) (?:order|package|parcel))\b", text):
        return "delivery"
    if re.search(r"\b(?:has|have) (?:it|my order|my parcel|the order) shipped\b|\bwhen will (?:my|the) (?:parcel|package|order) (?:arrive|get here)\b", text):
        return "delivery"
    if not re.search(r"\b(refund|reimbursement|fee|chargeback)\b", text) and (
        re.search(r"\b(total (?:amount|price|cost)|order (?:total|amount|price|cost)|how much (?:did i pay|was (?:it|the order))|what did (?:this|it|the order) set me back|amount (?:paid|charged))\b", text)
        or re.fullmatch(r"(?:what (?:is|was) the )?total[?.!]?", text.strip())
    ):
        return "order_total"
    if re.search(r"\brefund(?:s|ed)?\b", text) and (
        re.search(r"\b(?:refund history|completed refunds|past refunds|refund status|refunded orders|orders with refunds)\b", text)
        or re.search(r"\b(?:is|was|were|has|have)\b.*\b(?:done|completed|processed|refunded|posted)\b", text)
    ):
        return "refund_history"
    if re.search(r"\bhow much\b.*\b(?:refund|get back|money back)\b|\bwould i get\b.*\brefund\b|\b(?:estimate|potential|expected) refund\b", text):
        return "refund_estimate"
    if re.search(r"\b(?:pending|awaiting approval)\b", text):
        if re.search(r"\brefunds?\b", text):
            return "pending_refunds"
        if re.search(r"\b(?:delivery|deliveries|shipments?|shipping)\b", text):
            return "pending_deliveries"
    if re.search(r"\b(refund|reimbursement|money back)\b", text):
        return "refund"
    if re.search(r"\b(return|send it back)\b", text):
        return "return"
    if re.search(r"\b(damaged|defective|broken|not working|doesn't work|won't turn on)\b", text):
        return "defect"
    if re.match(r"^(?:what|when|how|why|can|do|does|is|are)\b", text) or text.endswith("?"):
        return "policy"
    return "unknown"


def issue_detail(message: str) -> str | None:
    text = ORDER_IDS.sub("", message.strip())
    if match := re.search(r"\b(?:because|reason\s*:|due to)\s+(.+)", text, re.I):
        return match.group(1).strip(" .")[:250] or None
    if re.search(r"\b(changed my mind|ordered by mistake|wrong item|no longer need(?: it)?|unwanted|duplicate purchase)\b", text, re.I):
        return text.strip(" .")[:250]
    if re.search(r"\b(crack(?:ed)?|dent(?:ed)?|won't charge|won't turn on|no power|broken (?:screen|port|cable|hinge)|water damage|missing parts)\b", text, re.I):
        return text.strip(" .")[:250]
    return None
