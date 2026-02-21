from __future__ import annotations

import time
from typing import Any, Dict, List, Mapping, Optional, Tuple

from nostall_os.mini_limit_detector import MiniLimitDetector


LIMIT_DETECTOR = MiniLimitDetector()


PHASES = ["Explore", "Refine", "Stabilize"]

PERSONA_ALIGNMENT: Dict[str, Dict[str, float]] = {
    "einstein": {"Refine": 1.0},
    "master": {"Stabilize": 1.0},
    "drift": {"Explore": 1.0},
    "feynman": {"Refine": 0.6, "Explore": 0.4},
}
PERSONA_HINTS: Dict[str, str] = {
    "einstein": "Structured reasoning with high clarity",
    "master": "Practical optimization and steady core control",
    "drift": "Exploration-focused drift adaptation",
    "feynman": "Creative curiosity with balanced rigor",
}


def choose_phase_from_centroid(centroid: Mapping[str, float]) -> str:
    """
    Map the centroid phase scalar into a discrete OS phase.
    """
    phase_val = centroid.get("phase", 0.5)
    if phase_val < 0.33:
        return "Explore"
    if phase_val < 0.66:
        return "Refine"
    return "Stabilize"

class PhaseScheduler:
    """
    Decide the current OS phase (Explore / Refine / Stabilize) and provide
    scaling parameters for LR, rollback, and hub/mini weighting.
    """

    def __init__(self, config: Dict[str, Any]) -> None:
        self.config = config
        self.thresholds = config.get("thresholds", {})
        self.presets = config.get("presets", {})
        self.rollback_map = config.get("rollback", {})
        self.weighting = config.get("weighting", {})
        self.phase = "Explore"
        self.persona_weight = float(config.get("persona_weight", 0.35))

    def decide_phase(self, metrics: Dict[str, float]) -> str:
        drift = metrics.get("drift", 0.0)
        sigma = metrics.get("sigma", 0.0)
        law_density = metrics.get("law_density", 0.0)

        t = self.thresholds
        if drift > t.get("drift_high", 0.15) or sigma < t.get("sigma_unstable", 0.5):
            return "Explore"
        if drift > t.get("drift_low", 0.04) or sigma < t.get("sigma_stable", 0.62):
            return "Refine"
        if law_density >= t.get("law_dense", 0.2):
            return "Stabilize"
        return "Refine"

    def lr_scale(self, phase: str) -> float:
        return float(self.presets.get("lr_scale", {}).get(phase, 1.0))

    def rollback_strength(self, phase: str) -> float:
        return float(self.rollback_map.get(phase, 0.1))

    def weight_preset(self, phase: str) -> Dict[str, float]:
        return self.weighting.get(phase, {})

    def run(
        self,
        metrics: Dict[str, float],
        centroid: Optional[Mapping[str, float]] = None,
        persona: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        reason: List[str] = []
        base_phase = self.decide_phase(metrics)
        reason.append("metric_policy")
        persona_bias: Dict[str, float] = {}
        persona_scores: Dict[str, float] = {phase: 0.0 for phase in PHASES}
        combined_scores: Dict[str, float] = {phase: 0.0 for phase in PHASES}
        persona_explanations: Dict[str, Dict[str, Any]] = {}

        metric_scores = {phase: 0.0 for phase in PHASES}
        metric_scores[base_phase] = 1.0

        if persona:
            persona_scores, persona_bias, persona_explanations = self._score_persona_phase(centroid, persona)
            reason.append("persona_influence")
        else:
            persona_scores = {phase: 1.0 / len(PHASES) for phase in PHASES}

        for phase in PHASES:
            combined_scores[phase] = (
                metric_scores.get(phase, 0.0) * (1.0 - self.persona_weight)
                + persona_scores.get(phase, 0.0) * self.persona_weight
            )

        if any(combined_scores.values()):
            phase = max(combined_scores, key=lambda key: combined_scores[key])
        else:
            phase = base_phase
        self.phase = phase
        limit_triggered = LIMIT_DETECTOR.should_limit()
        if limit_triggered:
            reason.append("mini_limit_triggered")
        return {
            "phase": phase,
            "lr_scale": self.lr_scale(phase),
            "rollback": self.rollback_strength(phase),
            "weighting": self.weight_preset(phase),
            "phase_source": "persona" if persona_bias else ("centroid" if centroid else "metrics"),
            "centroid_phase": centroid.get("phase") if centroid else None,
            "persona_bias": persona_bias,
            "persona_phase_scores": combined_scores,
            "persona_explanations": persona_explanations,
            "timestamp": time.time(),
            "metrics": metrics,
            "reason": reason,
            "force_single_mini": limit_triggered,
        }

    def _score_persona_phase(
        self,
        centroid: Optional[Mapping[str, float]],
        persona: Mapping[str, Any],
    ) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, Dict[str, Any]]]:
        raw_weights = persona.get("normalized_weights") or persona.get("persona_weights") or {}
        scores: Dict[str, float] = {phase: 0.0 for phase in PHASES}
        persona_bias: Dict[str, float] = {}
        explanations: Dict[str, Dict[str, Any]] = {}
        for name, value in raw_weights.items():
            key = str(name).lower()
            try:
                weight = float(value)
            except Exception:
                continue
            if weight <= 0:
                continue
            persona_bias[key] = weight
            alignment = PERSONA_ALIGNMENT.get(key, {})
            if not alignment:
                alignment = {"Refine": 1.0}
            direction = max(alignment.items(), key=lambda item: item[1])[0]
            for phase, boost in alignment.items():
                scores[phase] += weight * boost
            reasoning = self._build_persona_reason(key, direction, centroid)
            explanations[key] = {
                "direction": direction,
                "reason": reasoning["text"],
                "drift_tag": reasoning["drift_tag"],
                "core_tag": reasoning["core_tag"],
                "clarity_tag": reasoning["clarity_tag"],
                "phase_hint": reasoning["phase_hint"],
            }
        if centroid:
            scores["Explore"] += centroid.get("drift", 0.0) * 0.5
            scores["Refine"] += centroid.get("core", 0.0) * 0.4 + centroid.get("sigma", 0.0) * 0.2
            scores["Stabilize"] += centroid.get("sigma", 0.0) * 0.3 + centroid.get("core", 0.0) * 0.2
        total = sum(scores.values())
        if total <= 0:
            scores = {phase: 1.0 for phase in PHASES}
            total = float(len(PHASES))
        normalized = {phase: scores[phase] / total for phase in PHASES}
        for name, blob in explanations.items():
            direction = blob["direction"]
            blob["phase_score"] = normalized.get(direction, 0.0)
        return normalized, persona_bias, explanations

    def _build_persona_reason(
        self,
        persona_key: str,
        direction: str,
        centroid: Optional[Mapping[str, float]],
    ) -> Dict[str, str]:
        core_val = (centroid.get("core") if centroid else 0.0) or 0.0
        drift_val = (centroid.get("drift") if centroid else 0.0) or 0.0
        sigma_val = (centroid.get("sigma") if centroid else 0.0) or 0.0
        core_note = "strong core" if core_val > 0.6 else "balanced core"
        drift_note = "low drift" if drift_val < 0.3 else "high drift"
        sigma_note = "high clarity" if sigma_val > 0.6 else "moderate clarity"
        persona_hint = PERSONA_HINTS.get(persona_key, "Persona bias")
        phase_hint = choose_phase_from_centroid(centroid or {"phase": 0.5})
        explanation = (
            f"{persona_hint} nudges {direction.lower()} via {core_note}, {drift_note}, {sigma_note}."
        )
        if phase_hint:
            explanation += f" Centroid currently leans toward {phase_hint.lower()}."
        return {
            "text": explanation,
            "core_tag": core_note,
            "drift_tag": drift_note,
            "clarity_tag": sigma_note,
            "phase_hint": phase_hint,
        }
