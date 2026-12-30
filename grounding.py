"""Validate source-bounded policy responses before returning them."""
from collections.abc import Sequence

from policies import CHUNK_IDS, POLICIES, Evidence, precedence, tokens, vector


def grounded(answer: str, evidence: Sequence[Evidence], question: str) -> bool:
    if not evidence:
        return False
    citations = {chunk.citation for chunk in evidence}
    if len(citations) != len(evidence):
        return False
    # Exact extraction is the contract. It rejects paraphrases, added amounts and fabricated sections.
    if any(chunk.citation not in POLICIES
           or chunk.text != POLICIES[chunk.citation][1]
           or chunk.chunk_id != CHUNK_IDS[chunk.citation] for chunk in evidence):
        return False
    required = precedence(set(vector(tokens(question))))
    if required and tuple(chunk.citation for chunk in evidence) != required:
        return False
    return answer == " ".join(chunk.quote for chunk in evidence)
