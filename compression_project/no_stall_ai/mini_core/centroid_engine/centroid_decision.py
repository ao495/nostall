from typing import Dict
import math


def classify_direction(centroid: Dict[str, float]) -> str:
    """
    Heuristic direction label derived from centroid traits.
    """
    drift = centroid.get("drift", 0.0)
    phase = centroid.get("phase", 0.0)
    core = centroid.get("core", 0.0)
    if drift > 0.55:
        return "explore"
    if phase > 0.65:
        return "refine"
    if core > 0.65:
        return "stabilize"
    return "balanced"


def centroid_to_decision(centroid: Dict[str, float]) -> Dict[str, float]:
    """
    Translate the centroid vector into actionable metadata.
    """
    if not centroid:
        return {}

    magnitude = math.sqrt(sum(v * v for v in centroid.values()) / len(centroid))
    mode = classify_direction(centroid)
    bias = centroid.get("drift", 0.0)
    stability = centroid.get("sigma", 0.0)

    return {
        "mode": mode,
        "intensity": magnitude,
        "bias": bias,
        "stability": stability,
        "centroid": centroid,
    }
