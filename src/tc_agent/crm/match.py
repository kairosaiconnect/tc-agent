"""Fuzzy name lookup. Ambiguous matches are returned for the agent to confirm."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any


def normalize_name(value: str) -> str:
    text = (value or "").lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def score_name(query: str, candidate: str) -> float:
    left = normalize_name(query)
    right = normalize_name(candidate)
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    if left in right or right in left:
        return 0.92
    return SequenceMatcher(None, left, right).ratio()


def lookup_by_name(query: str, records: list[dict[str, Any]], *, key: str = "Name") -> dict[str, Any]:
    scored = []
    for record in records:
        score = score_name(query, str(record.get(key) or ""))
        if score >= 0.72:
            scored.append((score, record))
    scored.sort(key=lambda item: item[0], reverse=True)
    if not scored:
        return {"status": "not_found", "query": query, "matches": []}
    best = scored[0][0]
    close = [record for score, record in scored if best - score <= 0.08]
    if len(close) == 1 and best >= 0.86:
        return {"status": "found", "query": query, "record": close[0], "matches": close}
    return {
        "status": "ambiguous",
        "query": query,
        "matches": close,
        "ask": "More than one name is close. Ask which one before continuing.",
    }
