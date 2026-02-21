from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping


@dataclass(frozen=True)
class PersonaBlendResult:
    persona: str
    description: str
    centroid: Dict[str, float]
    contributions: Dict[str, float]
    persona_vector: Mapping[str, float]
