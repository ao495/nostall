
def normalize(x: float, min_val: float = 0.0, max_val: float = 1.0) -> float:
    """
    Clamp and scale a value into the 0-1 range.
    """
    if max_val <= min_val:
        return 0.0

    clamped = max(min(x, max_val), min_val)
    return (clamped - min_val) / (max_val - min_val)


def phase_to_scalar(phase: str) -> float:
    """
    Map canonical phase labels into a continuous scalar.
    """
    canonical = {
        "explore": 0.0,
        "refine": 0.5,
        "stabilize": 1.0,
    }
    return canonical.get(phase.lower(), 0.5) if isinstance(phase, str) else 0.5
