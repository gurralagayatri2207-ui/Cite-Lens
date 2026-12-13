from __future__ import annotations

import math

Key = tuple[str, int]


def precision_at_k(ranked: list[Key], gold: set[Key], k: int) -> float:
    return len(set(ranked[:k]) & gold) / k


def recall_at_k(ranked: list[Key], gold: set[Key], k: int) -> float:
    return len(set(ranked[:k]) & gold) / len(gold) if gold else 0.0


def reciprocal_rank(ranked: list[Key], gold: set[Key]) -> float:
    for i, key in enumerate(ranked, start=1):
        if key in gold:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: list[Key], gold: set[Key], k: int = 10) -> float:
    seen: set[Key] = set()
    dcg = 0.0
    for i, key in enumerate(ranked[:k], start=1):
        if key in gold and key not in seen:
            dcg += 1.0 / math.log2(i + 1)
            seen.add(key)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(gold), k) + 1))
    return dcg / ideal if ideal else 0.0


def aggregate(per_question: list[dict[str, float]]) -> dict[str, float]:
    if not per_question:
        return {}
    keys = per_question[0].keys()
    return {k: round(sum(q[k] for q in per_question) / len(per_question), 4) for k in keys}
