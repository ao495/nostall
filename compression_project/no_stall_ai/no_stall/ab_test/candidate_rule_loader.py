"""Rule loader for candidate API reduction policies."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


DEFAULT_RULE: Dict[str, Any] = {
    "rule_id": "api_reduce_default",
    "conditions": {
        "intent_type": [],
        "context_density_min": 0.0,
        "coherence_min": 0.0,
        "sigma_min": 0.0,
        "difficulty_max": 1.0,
        "context_redundancy_min": 0.0,
    },
    "action": "use_internal",
    "params": {
        "internal_cost_multiplier": 0.35,
        "internal_quality_penalty": 0.01,
    },
    "fallback": {
        "if_quality_drop": True,
        "rollback_threshold": {
            "coherence": 0.65,
            "sigma": 0.90,
        },
    },
}


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def load_rule(path: str | Path) -> Dict[str, Any]:
    rule_path = Path(path)
    if not rule_path.exists():
        return DEFAULT_RULE.copy()
    with rule_path.open("r", encoding="utf-8") as f:
        loaded = json.load(f)
    merged = DEFAULT_RULE.copy()
    merged.update(loaded)
    merged["conditions"] = {**DEFAULT_RULE["conditions"], **loaded.get("conditions", {})}
    merged["params"] = {**DEFAULT_RULE["params"], **loaded.get("params", {})}
    merged["fallback"] = {**DEFAULT_RULE["fallback"], **loaded.get("fallback", {})}
    rollback_default = DEFAULT_RULE["fallback"]["rollback_threshold"]
    rollback_loaded = loaded.get("fallback", {}).get("rollback_threshold", {})
    merged["fallback"]["rollback_threshold"] = {**rollback_default, **rollback_loaded}
    return merged


def _pick(record: Dict[str, Any], keys: List[str], default: Any = None) -> Any:
    for key in keys:
        if key in record and record[key] is not None:
            return record[key]
    return default


def evaluate_rule(rule: Dict[str, Any], record: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
    """Evaluate whether candidate rule should switch to internal route."""
    conditions = rule.get("conditions", {})
    intent_allow = conditions.get("intent_type", []) or []
    intent = _pick(record, ["intent_type", "intent", "task_type"], "")
    context_density = _as_float(_pick(record, ["context_density", "density", "input_density"], 0.0), 0.0)
    coherence = _as_float(_pick(record, ["coherence", "baseline_coherence", "quality_score"], 0.0), 0.0)
    sigma = _as_float(_pick(record, ["sigma", "baseline_sigma"], 0.0), 0.0)
    semantic_difficulty = _as_float(_pick(record, ["semantic_difficulty"], 1.0), 1.0)
    context_redundancy = _as_float(_pick(record, ["context_redundancy"], 0.0), 0.0)

    checks: Dict[str, Any] = {
        "intent": intent,
        "context_density": context_density,
        "coherence": coherence,
        "sigma": sigma,
        "semantic_difficulty": semantic_difficulty,
        "context_redundancy": context_redundancy,
        "matched": True,
        "failed_checks": [],
    }

    if intent_allow and intent not in intent_allow:
        checks["matched"] = False
        checks["failed_checks"].append("intent_type")
    if context_density < _as_float(conditions.get("context_density_min", 0.0), 0.0):
        checks["matched"] = False
        checks["failed_checks"].append("context_density_min")
    if coherence < _as_float(conditions.get("coherence_min", 0.0), 0.0):
        checks["matched"] = False
        checks["failed_checks"].append("coherence_min")
    if sigma < _as_float(conditions.get("sigma_min", 0.0), 0.0):
        checks["matched"] = False
        checks["failed_checks"].append("sigma_min")
    if semantic_difficulty > _as_float(conditions.get("difficulty_max", 1.0), 1.0):
        checks["matched"] = False
        checks["failed_checks"].append("difficulty_max")
    if context_redundancy < _as_float(conditions.get("context_redundancy_min", 0.0), 0.0):
        checks["matched"] = False
        checks["failed_checks"].append("context_redundancy_min")

    use_internal = checks["matched"] and rule.get("action") == "use_internal"
    return use_internal, checks
