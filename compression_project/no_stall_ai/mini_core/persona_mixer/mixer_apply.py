from __future__ import annotations

from typing import Mapping, Sequence

from ..centroid_engine.mini_vectorizer import mini_to_vector
from .base_mixer import build_persona_centroid, compute_persona_contributions
from .persona_profiles import get_persona_profile
from .types import PersonaBlendResult


def _mini_label(mini: object, index: int) -> str:
    candidate = None
    if hasattr(mini, "name"):
        candidate = getattr(mini, "name")
    if not candidate and hasattr(mini, "id"):
        candidate = getattr(mini, "id")
    if not candidate and isinstance(mini, Mapping):
        for key in ("name", "id", "label"):
            if key in mini and mini[key]:
                candidate = mini[key]
                break
    if not candidate:
        candidate = f"mini-{index}"
    return str(candidate)


def _build_vector_map(minis: Sequence[object]) -> Dict[str, Mapping[str, float]]:
    vector_map: Dict[str, Mapping[str, float]] = {}
    seen: Dict[str, int] = {}

    for idx, mini in enumerate(minis):
        label = _mini_label(mini, idx)
        seen[label] = seen.get(label, 0) + 1
        if seen[label] > 1:
            label = f"{label}-{seen[label]}"
        vector_map[label] = mini_to_vector(mini)

    return vector_map


def _blend_vector_map(
    vector_map: Mapping[str, Mapping[str, float]],
    target_vector: Mapping[str, float],
    persona_label: str,
    persona_description: str,
    manual_boosts: Mapping[str, float] | None = None,
) -> PersonaBlendResult:
    contributions = compute_persona_contributions(
        vector_map,
        target_vector,
        manual_boosts,
    )
    centroid = build_persona_centroid(vector_map, contributions)

    return PersonaBlendResult(
        persona=persona_label,
        description=persona_description,
        centroid=centroid,
        contributions=contributions,
        persona_vector=target_vector,
    )


def apply_persona(
    minis: Sequence[object],
    persona_name: str,
    manual_boosts: Mapping[str, float] | None = None,
) -> PersonaBlendResult:
    """
    Blend the provided minis into a persona-weighted centroid plus contribution map.
    """
    profile = get_persona_profile(persona_name)
    vector_map = _build_vector_map(minis)
    return _blend_vector_map(
        vector_map,
        profile["target_vector"],
        profile["name"],
        profile["description"],
        manual_boosts,
    )


def apply_custom_persona(
    minis: Sequence[object],
    persona_label: str,
    persona_description: str,
    persona_vector: Mapping[str, float],
) -> PersonaBlendResult:
    vector_map = _build_vector_map(minis)
    return _blend_vector_map(vector_map, persona_vector, persona_label, persona_description)
