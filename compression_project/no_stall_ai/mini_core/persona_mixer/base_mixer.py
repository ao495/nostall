from __future__ import annotations

import math
from typing import Dict, Mapping

from ..centroid_engine.mini_vectorizer import VECTOR_KEYS


def _vector_norm(vector: Mapping[str, float]) -> float:
    return math.sqrt(sum(vector.get(key, 0.0) ** 2 for key in VECTOR_KEYS)) + 1e-9


def _dot_product(vector: Mapping[str, float], target: Mapping[str, float]) -> float:
    return sum(vector.get(key, 0.0) * target.get(key, 0.0) for key in VECTOR_KEYS)


def compute_persona_scores(
    vectors: Mapping[str, Mapping[str, float]],
    target_vector: Mapping[str, float],
    base_bias: float = 0.02,
) -> Dict[str, float]:
    """Estimate how well each vector aligns with the persona target."""
    target_norm = _vector_norm(target_vector)
    scores: Dict[str, float] = {}
    for name, vector in vectors.items():
        dot = _dot_product(vector, target_vector)
        denom = (_vector_norm(vector) * target_norm) or 1e-9
        similarity = dot / denom
        scores[name] = max(similarity, 0.0) + base_bias
    return scores


def normalize_contributions(
    contributions: Mapping[str, float],
) -> Dict[str, float]:
    total = sum(contributions.values())
    if total <= 0:
        count = max(len(contributions), 1)
        return {name: 1.0 / count for name in contributions}
    return {name: value / total for name, value in contributions.items()}


def weighted_centroid(
    vectors: Mapping[str, Mapping[str, float]],
    contributions: Mapping[str, float],
) -> Dict[str, float]:
    """Build a centroid vector using normalized contribution weights."""
    centroid = {key: 0.0 for key in VECTOR_KEYS}
    for name, weight in contributions.items():
        vector = vectors.get(name, {})
        for key in VECTOR_KEYS:
            centroid[key] += vector.get(key, 0.0) * weight
    return centroid


def compute_persona_contributions(
    vectors: Mapping[str, Mapping[str, float]],
    persona_vector: Mapping[str, float],
    manual_boosts: Mapping[str, float] | None = None,
) -> Dict[str, float]:
    scores = compute_persona_scores(vectors, persona_vector)
    if manual_boosts:
        for name, boost in manual_boosts.items():
            if name in scores:
                scores[name] = max(scores[name] + boost, 0.0)
    return normalize_contributions(scores)


def build_persona_centroid(
    vectors: Mapping[str, Mapping[str, float]],
    contributions: Mapping[str, float],
) -> Dict[str, float]:
    return weighted_centroid(vectors, contributions)
