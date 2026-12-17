from typing import List, Dict

# Built-in domain knowledge base (expandable to external docs or vector DBs)
KNOWLEDGE_BASE: List[Dict[str, str]] = [
    {
        "topic": "finance_precision",
        "tags": "bank transfer interest money finance balance amount overdraft",
        "content": "Financial calculations must validate non-negative amounts, prevent overdrafts, and avoid floating-point drift by rounding to 2 decimal places or using Decimal."
    },
    {
        "topic": "security_passwords",
        "tags": "password validate security auth strength special character",
        "content": "Password validators must check minimum length (8+), uppercase, lowercase, digit, and special character, and safely reject None or non-string inputs."
    },
    {
        "topic": "security_masking",
        "tags": "credit card mask sanitize username security input",
        "content": "Never expose full sensitive strings. Strip non-digits before masking credit cards, and validate strict length bounds before returning masked output."
    },
    {
        "topic": "math_safety",
        "tags": "divide division zero list average math window",
        "content": "Always guard against ZeroDivisionError, empty lists, None inputs, and invalid window sizes (window <= 0 or window > len(values)) by raising ValueError."
    },
    {
        "topic": "algorithms_search",
        "tags": "binary search sort merge list algorithm time overlap",
        "content": "Binary search requires O(log n) bounds checking (low <= high). Interval overlap checks must first validate start1 <= end1 and start2 <= end2."
    },
]


class KnowledgeEngine:
    """Retrieves relevant external domain knowledge (RAG) for the Reasoning Engine."""

    def retrieve(self, query: str, top_k: int = 2) -> List[str]:
        query_words = {w.lower().strip("(),.?") for w in query.split() if len(w) > 2}
        scored = []

        for doc in KNOWLEDGE_BASE:
            tag_words = set(doc["tags"].split())
            overlap = len(query_words.intersection(tag_words))
            if overlap > 0:
                scored.append((overlap, f"[{doc['topic']}] {doc['content']}"))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_k]]