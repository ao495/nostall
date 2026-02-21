WEIGHTS = {
    "build": 0.30,
    "test": 0.40,
    "lint": 0.15,
    "diff": 0.15,
}


def compute_score(parts: dict) -> float:
    return sum(WEIGHTS[key] * parts.get(key, 0.0) for key in WEIGHTS)
