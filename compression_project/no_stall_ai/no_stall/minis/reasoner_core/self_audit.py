from __future__ import annotations

import copy
from typing import Any, Dict, List, Tuple

try:
    from .rule_candidate_loader import load_top_rule_candidates
except ImportError:
    from no_stall.minis.reasoner_core.rule_candidate_loader import load_top_rule_candidates


def generate_self_audit(payload: Dict[str, Any], result: Dict[str, Any]) -> Dict[str, Any]:
    """
    最小 self-audit:
    スコア弱点を抽出し、改善方針を短く返す。
    """
    scores = result.get("scores", {}) if isinstance(result.get("scores"), dict) else {}
    meta = result.get("meta", {}) if isinstance(result.get("meta"), dict) else {}
    policy_mode = meta.get("policy_mode_selected") or meta.get("policy_mode_requested") or "auto"

    weak_key = "unknown"
    weak_value = None
    candidates = [
        ("coherence", scores.get("coherence")),
        ("stability", scores.get("stability")),
        ("reward_gain", scores.get("reward_gain")),
    ]
    numeric = [(k, float(v)) for k, v in candidates if isinstance(v, (int, float))]
    if numeric:
        weak_key, weak_value = min(numeric, key=lambda x: x[1])

    recommended_policy, policy_reason, rule_hits, policy_source = _select_policy_from_scores(scores)

    return {
        "weak_point": scores,
        "reflection": f"Reasoning drift detected. Policy={policy_mode}",
        "suggested_fix": f"switch to {recommended_policy} / strengthen constraints",
        "focus_metric": weak_key,
        "focus_value": round(weak_value, 4) if isinstance(weak_value, float) else None,
        "strategy": "minimal_self_audit_v1",
        "audit_source": "reasoner_core",
        "input_task": payload.get("task", ""),
        "recommended_policy": recommended_policy,
        "policy_reason": policy_reason,
        "rule_hits": rule_hits,
        "policy_source": policy_source,
    }


def build_retry_payload(payload: Dict[str, Any], audit: Dict[str, Any]) -> Dict[str, Any]:
    """
    retry 用 payload を生成:
    policy を constraint-first に寄せ、audit を付与する。
    """
    fixed = copy.deepcopy(payload)
    meta = fixed.get("meta")
    if not isinstance(meta, dict):
        meta = {}
        fixed["meta"] = meta

    recommended_policy = str(audit.get("recommended_policy") or "constraint-first")
    meta["policy_mode"] = recommended_policy
    meta["retry_reason"] = "self_audit_triggered"
    fixed["audit_note"] = audit
    return fixed


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _select_policy_from_scores(scores: Dict[str, Any]) -> Tuple[str, str, List[str], str]:
    """
    指標ベースの policy 選択ルール（強化版E）。
    優先度:
      1) drift > 0.35 -> structure-first
      2) reward_gain < 0.45 -> exploration
      3) stability < 0.55 -> safety-first
      4) coherence < 0.60 -> constraint-first
      5) default -> hybrid
    """
    drift = _safe_float(scores.get("drift"), 1.0)
    reward_gain = _safe_float(scores.get("reward_gain"), 0.0)
    stability = _safe_float(scores.get("stability"), 0.0)
    coherence = _safe_float(scores.get("coherence"), 0.0)

    learned_policy, learned_reason, learned_hits = _select_policy_from_learned_rules(scores)
    if learned_policy is not None:
        return learned_policy, learned_reason, learned_hits, "rule_candidate_v1"

    rule_hits: List[str] = []
    if drift > 0.35:
        rule_hits.append("drift_high")
        return "structure-first", "drift high, prioritize structural anchoring", rule_hits, "static_rules"
    if reward_gain < 0.45:
        rule_hits.append("reward_low")
        return "exploration", "reward gain low, explore alternate path", rule_hits, "static_rules"
    if stability < 0.55:
        rule_hits.append("stability_low")
        return "safety-first", "stability low, enforce conservative route", rule_hits, "static_rules"
    if coherence < 0.60:
        rule_hits.append("coherence_low")
        return "constraint-first", "coherence low, tighten constraints", rule_hits, "static_rules"

    rule_hits.append("balanced")
    return "hybrid", "scores balanced, use hybrid optimization", rule_hits, "static_rules"


def _select_policy_from_learned_rules(scores: Dict[str, Any]) -> Tuple[str | None, str, List[str]]:
    candidates = load_top_rule_candidates(top_k=3, min_confidence=0.1)
    if not candidates:
        return None, "", []

    matched: List[Dict[str, Any]] = []
    for rule in candidates:
        condition = rule.get("condition", {})
        if not isinstance(condition, dict):
            continue
        rule_hit = str(condition.get("rule_hit", "")).strip()
        if not rule_hit:
            continue
        if _rule_hit_matches_scores(rule_hit, scores):
            matched.append(rule)

    if not matched:
        return None, "", []

    matched.sort(key=lambda r: _safe_float(r.get("weighted_score"), 0.0), reverse=True)
    top = matched[0]
    policy = str(top.get("recommended_policy") or "").strip() or None
    if policy is None:
        return None, "", []
    reason = (
        f"learned rule matched: {((top.get('condition') or {}).get('rule_hit'))}, "
        f"confidence={_safe_float(top.get('confidence'), 0.0):.3f}, "
        f"impact={_safe_float(top.get('impact_core_score'), 0.0):.3f}, "
        f"weight={_safe_float(top.get('weight_next'), _safe_float(top.get('weight'), 1.0)):.3f}, "
        f"score={_safe_float(top.get('policy_score'), _safe_float(top.get('weighted_score'), 0.0)):.4f}"
    )
    rule_hit = str((top.get("condition") or {}).get("rule_hit", "unknown"))
    return policy, reason, [rule_hit]


def _rule_hit_matches_scores(rule_hit: str, scores: Dict[str, Any]) -> bool:
    drift = _safe_float(scores.get("drift"), 1.0)
    reward_gain = _safe_float(scores.get("reward_gain"), 0.0)
    stability = _safe_float(scores.get("stability"), 0.0)
    coherence = _safe_float(scores.get("coherence"), 0.0)

    normalized = rule_hit.strip().lower()
    if normalized == "drift_high":
        return drift > 0.35
    if normalized == "reward_low":
        return reward_gain < 0.45
    if normalized == "stability_low":
        return stability < 0.55
    if normalized == "coherence_low":
        return coherence < 0.60
    if normalized == "balanced":
        return (
            drift <= 0.35
            and reward_gain >= 0.45
            and stability >= 0.55
            and coherence >= 0.60
        )
    return False
