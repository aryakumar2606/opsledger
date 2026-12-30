import math
import re
from collections import Counter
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
    score: float
    chunk_id: str
    method: str

    @property
    def quote(self) -> str:
        return f"{self.text} [{self.citation}]"


CHUNK_IDS = {citation: f"P{index:02d}" for index, citation in enumerate(POLICIES, 1)}
CONCEPTS = {
    "broken": "defective", "damaged": "defective", "defect": "defective",
    "returns": "return", "refunds": "refund", "reimbursement": "refund",
    "deadline": "window", "european": "eu", "fees": "fee", "charge": "fee",
    "ship": "dispatch", "dispatches": "dispatch", "dispatched": "dispatch", "ships": "dispatch",
    "shipment": "shipping", "shipments": "shipping", "parcels": "shipping",
    "repairs": "repair", "fix": "repair", "replacements": "replacement",
    "suspicious": "fraud", "scam": "fraud", "duplicates": "duplicate",
}
UNSUPPORTED_TERMS = {"bitcoin", "currency", "currencies", "gift", "coupon", "coupons",
                     "paypal", "hours", "weekends", "international", "tax", "taxes"}


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def vector(words: list[str]) -> Counter:
    return Counter(CONCEPTS.get(word, word) for word in words)


def cosine(left: Counter, right: Counter) -> float:
    dot = sum(count * right[word] for word, count in left.items())
    if not dot:
        return 0.0
    return dot / math.sqrt(sum(n * n for n in left.values()) * sum(n * n for n in right.values()))


KEYWORDS = {key: Counter(keywords.split()) for key, (keywords, _) in POLICIES.items()}
VECTORS = {key: vector(keywords.split()) for key, (keywords, _) in POLICIES.items()}
AVG_LENGTH = sum(map(Counter.total, KEYWORDS.values())) / len(KEYWORDS)
IDF = {
    term: math.log(1 + (len(KEYWORDS) - frequency + 0.5) / (frequency + 0.5))
    for term, frequency in Counter(term for document in KEYWORDS.values() for term in document).items()
}


def bm25(words: set[str], document: Counter) -> float:
    normalization = 1.2 * (0.25 + 0.75 * document.total() / AVG_LENGTH)
    return sum(IDF[word] * count * 2.2 / (count + normalization)
               for word in words if (count := document[word]))


def rank_fusion(*rankings: dict[str, float], rank_constant: int = 60) -> dict[str, float]:
    fused = Counter()
    for ranking in rankings:
        for rank, (key, _) in enumerate(sorted(
            ((key, score) for key, score in ranking.items() if score > 0),
            key=lambda item: (-item[1], item[0]),
        ), 1):
            fused[key] += 1 / (rank_constant + rank)
    return dict(fused)


def precedence(words: set[str]) -> tuple[str, ...]:
    base_window, base_fee = "Refund Policy §1", "Refund Policy §2"
    window = words & {"window", "deadline", "days", "long", "late"}
    fee = words & {"restocking", "fee", "fees"}
    if words & {"defect", "defective", "broken"} and (window or fee or words & {"refund", "return"}):
        return base_window, base_fee, "Defective Goods Addendum §1"
    if "enterprise" in words and fee:
        return base_fee, "Account Tier Rules §1"
    if words & {"eu", "european"} and (window or words & {"refund", "return"}):
        return base_window, "Regional Exceptions §1"
    return ()


def retrieve(question: str, method: str = "hybrid") -> list[Evidence]:
    words = set(tokens(question))
    if words & UNSUPPORTED_TERMS:
        return []
    normalized = vector(list(words))
    required = precedence(words if method == "keyword" else set(normalized))
    if method == "keyword":
        scores = {key: len(words & document.keys()) for key, document in KEYWORDS.items()}
        best = max(scores.values())
        matches = [key for key, score in scores.items()
                   if score == best and (best >= 2 or best and words & {"warranty", "sla", "fraud"})]
    elif method == "hybrid":
        lexical = {key: bm25(words, document) for key, document in KEYWORDS.items()}
        semantic = {key: cosine(normalized, document) for key, document in VECTORS.items()}
        scores = rank_fusion(lexical, semantic)
        # Require two supported concepts, or one explicit department/topic marker.
        eligible = [key for key in scores if len(normalized.keys() & VECTORS[key].keys()) >= 2
                    or normalized.keys() & VECTORS[key].keys() & {"warranty", "sla", "fraud"}]
        matches = sorted(eligible, key=lambda key: (-scores[key], -semantic[key], key))[:1]
    else:
        raise ValueError("OPS_RETRIEVAL must be keyword or hybrid")
    return [Evidence(key, POLICIES[key][1], round(scores.get(key, 0), 6), CHUNK_IDS[key], method)
            for key in (required or matches)]
