from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence

from .mixer_apply import apply_custom_persona, apply_persona
from .persona_profiles import PROFILES
from .types import PersonaBlendResult


LOG_PATH = Path("logs/generation_log.jsonl")
_latest_blend: Optional[PersonaBlendResult] = None


AXES = ["xp", "sigma", "drift", "core", "phase"]


def _append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fd:
        fd.write(json.dumps(record, ensure_ascii=False) + "\n")


def build_mini_signatures(
    mini_registry: Mapping[str, Mapping[str, Any]]
) -> Sequence[Dict[str, float]]:
    """Turn the registry entries into normalized vectors for persona blending."""
    snapshots: list[Dict[str, float]] = []
    for mini_id, info in sorted(mini_registry.items()):
        experience = float(info.get("experience", 0.0))
        health = float(info.get("health", 1.0))
        drift = float(info.get("drift", 0.0))
        core = float(info.get("core_strength", info.get("core", 0.3)))
        phase = info.get("phase", "refine")
        snapshots.append(
            {
                "name": mini_id,
                "xp_density": max(0.0, min(1.0, experience)),
                "sigma": max(0.0, min(1.0, health)),
                "drift": max(0.0, min(1.0, drift)),
                "core_strength": max(0.0, min(1.0, core)),
                "phase": phase,
            }
        )
    return snapshots


def record_persona_generation(
    mini_registry: Mapping[str, Mapping[str, Any]],
    persona_name: str = "master",
    goal: str = "generation_cycle",
    manual_boosts: Optional[Mapping[str, float]] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> PersonaBlendResult:
    """Blend the current minis into a persona vector and log the event."""
    global _latest_blend

    builds = build_mini_signatures(mini_registry)
    blend = apply_persona(builds, persona_name, manual_boosts=manual_boosts)
    global _latest_blend
    _latest_blend = blend
    entry = _build_entry(blend, goal, len(builds), extra)
    _append_jsonl(LOG_PATH, entry)
    return blend


def _build_entry(blend: PersonaBlendResult, goal: str, mini_count: int, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "goal": goal,
        "persona": blend.persona,
        "description": blend.description,
        "centroid": blend.centroid,
        "contributions": blend.contributions,
        "mini_count": mini_count,
        "meta": extra or {},
    }


def combine_persona_targets(weights: Mapping[str, float]) -> Mapping[str, float]:
    normalized = _normalize_weights(weights)
    if not normalized:
        equal = 1.0 / len(PROFILES)
        normalized = {name: equal for name in PROFILES}
    target: Dict[str, float] = {}
    for axis in AXES:
        target[axis] = sum(
            normalized.get(name, 0.0) * PROFILES[name]["target_vector"].get(axis, 0.0)
            for name in normalized
        )
    return target


def _normalize_weights(weights: Mapping[str, float]) -> Dict[str, float]:
    cleaned: Dict[str, float] = {}
    total = 0.0
    for name, value in weights.items():
        if name not in PROFILES:
            continue
        try:
            score = float(value)
        except Exception:
            continue
        if score <= 0:
            continue
        cleaned[name] = score
        total += score
    if total <= 0 or not cleaned:
        return {}
    return {name: score / total for name, score in cleaned.items()}


def record_persona_tuning(
    mini_registry: Mapping[str, Mapping[str, Any]],
    weights: Mapping[str, float],
    persona_label: str = "Custom Persona",
    description: Optional[str] = None,
) -> PersonaBlendResult:
    builds = build_mini_signatures(mini_registry)
    normalized = _normalize_weights(weights)
    if not normalized:
        raise ValueError("Weights must include at least one valid persona.")
    target_vector = combine_persona_targets(normalized)
    desc = description or f"Custom blend ({', '.join(f'{k}:{(v*100):.0f}%' for k,v in normalized.items())})"
    blend = apply_custom_persona(builds, persona_label, desc, target_vector)
    entry = _build_entry(
        blend,
        goal="persona_tune",
        mini_count=len(builds),
        extra={"weights": normalized},
    )
    _append_jsonl(LOG_PATH, entry)
    global _latest_blend
    _latest_blend = blend
    return blend


def get_latest_persona_blend() -> Optional[PersonaBlendResult]:
    return _latest_blend
