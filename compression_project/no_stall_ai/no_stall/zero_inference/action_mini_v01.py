from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _ensure_list(value: Any) -> List[Any]:
    return list(value) if isinstance(value, list) else []


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _append_jsonl(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def feature_vector_from_action_v01(
    *,
    action: Dict[str, Any],
    state: Dict[str, Any],
    goal_map: Dict[str, Any],
) -> Dict[str, Any]:
    ui_map_mini = _ensure_dict(state.get("ui_map_mini"))
    structure = _ensure_dict(ui_map_mini.get("structure_features"))
    ui_bias = _ensure_dict(action.get("ui_map_mini_bias"))
    ref = _ensure_dict(ui_bias.get("reference"))
    goal_intent = str(_ensure_dict(goal_map).get("intent", "unknown")).lower()
    action_intent = str(action.get("action_intent", "unknown")).lower()

    return {
        "visible_target_count": int(_safe_float(structure.get("visible_target_count", 0), 0)),
        "ui_map_bonus": _safe_float(ui_bias.get("bonus", 0.0), 0.0),
        "best_memory_score": _safe_float(ui_bias.get("best_memory_score", 0.0), 0.0),
        "goal_similarity": _safe_float(ref.get("goal_similarity", 0.0), 0.0),
        "score_base": _safe_float(action.get("score_base", action.get("score", 0.0)), 0.0),
        "action_intent": action_intent,
        "goal_intent": goal_intent,
    }


def score_adjustment_v01(features: Dict[str, Any]) -> Dict[str, Any]:
    visible_target_count = int(_safe_float(features.get("visible_target_count", 0), 0))
    ui_map_bonus = _safe_float(features.get("ui_map_bonus", 0.0), 0.0)
    best_memory_score = _safe_float(features.get("best_memory_score", 0.0), 0.0)
    goal_similarity = _safe_float(features.get("goal_similarity", 0.0), 0.0)
    action_intent = str(features.get("action_intent", "unknown")).lower()
    goal_intent = str(features.get("goal_intent", "unknown")).lower()

    delta = 0.0
    reasons: List[str] = []

    if visible_target_count > 0:
        delta += min(0.30, 0.08 * visible_target_count)
        reasons.append("visible_target_present")
    else:
        delta -= 0.18
        reasons.append("visible_target_absent")

    if ui_map_bonus > 0.0:
        delta += min(0.10, ui_map_bonus * 0.15)
        reasons.append("semantic_memory_support")

    if best_memory_score > 0.0:
        delta += max(-0.03, min(0.08, (best_memory_score - 0.5) * 0.08))
        reasons.append("memory_match")

    if goal_similarity > 0.0:
        delta += min(0.06, goal_similarity * 0.10)
        reasons.append("goal_alignment")

    if goal_intent != "unknown" and action_intent == goal_intent:
        delta += 0.08
        reasons.append("intent_match")

    if goal_intent == "confirm" and action_intent in {"save", "confirm", "apply", "ok"}:
        delta += 0.05
        reasons.append("confirm_path_support")

    confidence = min(1.0, abs(delta) / 0.35)
    return {
        "delta": round(delta, 6),
        "features": features,
        "policy_info": {
            "reason": reasons,
            "confidence": round(confidence, 6),
        },
    }


def compute_action_bias_v01(
    *,
    action: Dict[str, Any],
    state: Dict[str, Any],
    goal_map: Dict[str, Any],
) -> Dict[str, Any]:
    features = feature_vector_from_action_v01(action=action, state=state, goal_map=goal_map)
    return score_adjustment_v01(features)


def log_action_bias_v01(path: str, payload: Dict[str, Any]) -> None:
    if not str(path).strip():
        return
    _append_jsonl(Path(path), payload)
