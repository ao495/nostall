from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _rule_signature(rule: Dict[str, Any]) -> Tuple[str, str]:
    cond = rule.get("if", {}) if isinstance(rule, dict) else {}
    then = rule.get("then", {}) if isinstance(rule, dict) else {}
    next_mode = str(then.get("next_mode", ""))
    drift_gt = str(cond.get("drift_gt", ""))
    return next_mode, drift_gt


def apply_rule_candidates(
    state: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    *,
    min_confidence: float = 0.55,
    max_new_rules: int = 3,
) -> Dict[str, Any]:
    rules = state.setdefault("rules", [])
    if not isinstance(rules, list):
        rules = []
        state["rules"] = rules

    existing = { _rule_signature(r): i for i, r in enumerate(rules) if isinstance(r, dict) }
    added = 0
    updated = 0

    for cand in candidates:
        if not isinstance(cand, dict):
            continue
        conf = float(cand.get("confidence", 0.0) or 0.0)
        if conf < min_confidence:
            continue

        sig = _rule_signature(cand)
        if sig in existing:
            idx = existing[sig]
            current = rules[idx]
            if isinstance(current, dict):
                current_weight = float(current.get("weight", 0.0) or 0.0)
                current["weight"] = round(min(1.0, current_weight + 0.05), 6)
                current["confidence"] = max(float(current.get("confidence", 0.0) or 0.0), conf)
                current["source"] = current.get("source", "auto")
                current["enabled"] = bool(current.get("enabled", True))
                updated += 1
            continue

        if added >= max_new_rules:
            break

        new_rule = {
            "id": str(cand.get("id") or f"auto_rule_{len(rules)+1}"),
            "if": dict(cand.get("if", {}) or {}),
            "then": dict(cand.get("then", {}) or {}),
            "weight": float(cand.get("weight", 0.05) or 0.05),
            "enabled": bool(cand.get("enabled", True)),
            "source": "auto",
            "confidence": conf,
        }
        rules.append(new_rule)
        existing[sig] = len(rules) - 1
        added += 1

    state.setdefault("law_discovery", {})
    state["law_discovery"]["last_added"] = added
    state["law_discovery"]["last_updated"] = updated
    state["law_discovery"]["candidate_count"] = len(candidates)
    return state

