from typing import Dict, List, Mapping, Sequence

from .normalizers import normalize, phase_to_scalar

VECTOR_KEYS = ["xp", "sigma", "drift", "core", "phase"]


def _get_attribute(source, attr, default=0.0):
    if isinstance(source, Mapping):
        return source.get(attr, default)
    return getattr(source, attr, default)


def mini_to_vector(mini) -> Dict[str, float]:
    """
    Convert a Mini object (or dict) into a normalized vector dict.
    """
    xp = _get_attribute(mini, "xp_density", _get_attribute(mini, "xp", 0.0))
    sigma = _get_attribute(mini, "sigma", 0.0)
    drift = _get_attribute(mini, "drift", 0.0)
    core = _get_attribute(mini, "core_strength", _get_attribute(mini, "core", 0.0))
    phase = _get_attribute(mini, "phase", "refine")

    return {
        "xp": normalize(xp),
        "sigma": normalize(1.0 - sigma),
        "drift": normalize(abs(drift)),
        "core": normalize(core),
        "phase": phase_to_scalar(phase),
    }


def mini_vector_list(mini_list: Sequence) -> List[Dict[str, float]]:
    """
    Batch convert a sequence of Minis into vector dicts.
    """
    return [mini_to_vector(mini) for mini in mini_list]
