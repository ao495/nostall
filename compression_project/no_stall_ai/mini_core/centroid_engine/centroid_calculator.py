from typing import Dict, Iterable, List, Mapping, Sequence


def derive_weight(vector: Mapping[str, float]) -> float:
    """
    Weight stable Minis higher via xp/core and penalize noisy sigma.
    """
    xp = vector.get("xp", 0.0)
    core = vector.get("core", 0.0)
    sigma = vector.get("sigma", 0.0)
    return xp * core * (1.0 / (sigma + 1e-6))


def centroid(vectors: Sequence[Mapping[str, float]]) -> Dict[str, float]:
    """
    Compute a weighted centroid over the provided vectors.
    """
    if not vectors:
        return {}

    weights = [derive_weight(v) for v in vectors]
    total_weight = sum(weights)
    if total_weight <= 0:
        weights = [1.0] * len(vectors)
        total_weight = len(vectors)

    keys = list(vectors[0].keys())
    accumulator = {key: 0.0 for key in keys}

    for vector, weight in zip(vectors, weights):
        for key in keys:
            accumulator[key] += vector.get(key, 0.0) * weight

    return {key: accumulator[key] / total_weight for key in keys}
