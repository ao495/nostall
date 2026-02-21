"""Metric helpers used to evaluate AI responses for stalling."""

from __future__ import annotations

import math
from collections import Counter
from typing import Iterable


def _tokenise(text: str) -> list[str]:
    return [tok for tok in text.lower().split() if tok]


def lexical_diversity(text: str) -> float:
    """Return the ratio of unique tokens to total tokens (0-1)."""

    tokens = _tokenise(text)
    if not tokens:
        return 0.0
    return len(set(tokens)) / len(tokens)


def self_similarity(text: str, history: Iterable[str]) -> float:
    """Return the maximum token Jaccard similarity against the history (0-1)."""

    tokens = set(_tokenise(text))
    if not tokens or not history:
        return 0.0
    max_sim = 0.0
    for previous in history:
        prev_tokens = set(_tokenise(previous))
        if not prev_tokens:
            continue
        intersection = len(tokens & prev_tokens)
        union = len(tokens | prev_tokens)
        if union:
            max_sim = max(max_sim, intersection / union)
    return max_sim


def length_delta(text: str, reference: str | None) -> float:
    """Return the normalised absolute length delta relative to reference (0-1)."""

    if reference is None:
        return 0.0
    a = len(text)
    b = len(reference)
    if b == 0:
        return 1.0 if a else 0.0
    return min(1.0, abs(a - b) / b)


def entropy_like(text: str) -> float:
    """Return a normalised entropy-like score based on character frequency (0-1)."""

    if not text:
        return 0.0
    counts = Counter(text)
    total = sum(counts.values())
    entropy = 0.0
    for count in counts.values():
        prob = count / total
        entropy -= prob * math.log(prob, 2)
    max_entropy = math.log(len(counts), 2) if len(counts) > 1 else 1.0
    if max_entropy == 0:
        return 0.0
    return max(0.0, min(1.0, entropy / max_entropy))
