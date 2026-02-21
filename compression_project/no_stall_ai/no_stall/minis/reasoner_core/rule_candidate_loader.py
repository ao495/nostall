from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_RULE_CANDIDATE_PATH = (
    Path(__file__).resolve().parents[3] / "no_stall" / "research" / "rule_candidate_v1.json"
)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _rule_weight(rule: Dict[str, Any]) -> float:
    """
    Rule重み:
      confidence 50%
      support 20%
      impact_core_score 20%
      impact_drift_reduction 10%
    """
    confidence = _safe_float(rule.get("confidence"), 0.0)
    support = _safe_float(rule.get("support"), 0.0)
    impact_core = max(0.0, _safe_float(rule.get("impact_core_score"), 0.0))
    impact_drift = max(0.0, _safe_float(rule.get("impact_drift_reduction"), 0.0))
    impact = impact_core + impact_drift * 0.5
    learned_weight = _safe_float(rule.get("weight_next"), _safe_float(rule.get("weight"), 1.0))
    learned_weight = max(0.5, min(3.0, learned_weight))
    # D3: confidence * impact * weight を中核にしつつ、supportを補助に使う
    policy_score = confidence * max(impact, 0.0001) * learned_weight
    stable_term = (confidence * 0.6 + support * 0.2 + impact * 0.2) * learned_weight
    return policy_score + stable_term * 0.1


def load_top_rule_candidates(
    top_k: int = 3,
    min_confidence: float = 0.0,
    path: str | None = None,
) -> List[Dict[str, Any]]:
    """
    rule_candidate_v1 から上位ルールを読み込む。
    """
    env_path = os.getenv("NOSTALL_RULE_CANDIDATE_PATH")
    file_path = Path(path or env_path or DEFAULT_RULE_CANDIDATE_PATH)
    if not file_path.exists():
        return []

    try:
        payload = json.loads(file_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []

    rules = payload.get("rules", [])
    if not isinstance(rules, list):
        return []

    filtered = []
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        conf = _safe_float(rule.get("confidence"), 0.0)
        if conf < min_confidence:
            continue
        rule = dict(rule)
        rule["weighted_score"] = round(_rule_weight(rule), 6)
        rule["policy_score"] = rule["weighted_score"]
        filtered.append(rule)

    filtered.sort(key=lambda r: _safe_float(r.get("weighted_score"), 0.0), reverse=True)
    return filtered[: max(1, top_k)]
