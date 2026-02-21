from __future__ import annotations

from typing import Dict, TypedDict


class PersonaProfile(TypedDict):
    name: str
    description: str
    target_vector: Dict[str, float]


PROFILES: Dict[str, PersonaProfile] = {
    "einstein": {
        "name": "Einstein",
        "description": "Abstract reasoning with high stability and core alignment.",
        "target_vector": {
            "xp": 0.6,
            "sigma": 0.9,
            "drift": 0.1,
            "core": 0.85,
            "phase": 0.45,
        },
    },
    "master": {
        "name": "師匠",
        "description": "Practical optimizer with elevated core and steady drift control.",
        "target_vector": {
            "xp": 0.75,
            "sigma": 0.8,
            "drift": 0.05,
            "core": 0.9,
            "phase": 0.55,
        },
    },
    "drift": {
        "name": "Drift-Heavy",
        "description": "Exploratory persona that embraces drift and loose sigma.",
        "target_vector": {
            "xp": 0.5,
            "sigma": 0.4,
            "drift": 0.8,
            "core": 0.6,
            "phase": 0.25,
        },
    },
    "feynman": {
        "name": "Feynman",
        "description": "Creative interrogator with balanced structure and curiosity.",
        "target_vector": {
            "xp": 0.65,
            "sigma": 0.6,
            "drift": 0.35,
            "core": 0.75,
            "phase": 0.6,
        },
    },
}


def get_persona_profile(name: str) -> PersonaProfile:
    key = name.lower()
    if key not in PROFILES:
        raise KeyError(f"Unknown persona profile '{name}'. Available: {list(PROFILES)}")
    return PROFILES[key]
