from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_V21_PATH = Path("no_stall/reasoning/config/v21_physics_defaults.json")


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def _ensure_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    return {}


def _ensure_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return list(value)
    return []


def _tokenize(text: str) -> List[str]:
    return [t for t in str(text).lower().replace("_", " ").replace("-", " ").split() if t]


def _risk_penalty(risk: str) -> float:
    table = {"low": 0.1, "mid": 0.4, "high": 0.85}
    return table.get(str(risk).lower(), 0.5)


def _load_v21_defaults(path: Optional[Path]) -> Dict[str, Any]:
    p = path or DEFAULT_V21_PATH
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            return payload
    except Exception:
        return {}
    return {}


def _resolve_weights_and_variants(defaults: Dict[str, Any], parallel: bool) -> tuple[Dict[str, float], List[Dict[str, float]], Dict[str, float]]:
    action_cfg = _ensure_dict(defaults.get("action_scoring_v21"))
    configured_w = _ensure_dict(action_cfg.get("weights"))

    base_w = {
        "semantic": _safe_float(configured_w.get("semantic", 0.42), 0.42),
        "coverage": _safe_float(configured_w.get("coverage", 0.26), 0.26),
        "drift": _safe_float(configured_w.get("drift", 0.17), 0.17),
        "risk": _safe_float(configured_w.get("risk", 0.11), 0.11),
        "entropy_adj": _safe_float(configured_w.get("entropy_adj", 0.04), 0.04),
    }

    variant_list = _ensure_list(action_cfg.get("parallel_variants"))
    parsed_variants: List[Dict[str, float]] = []
    for item in variant_list:
        vi = _ensure_dict(item)
        parsed_variants.append(
            {
                "semantic": _safe_float(vi.get("semantic", base_w["semantic"]), base_w["semantic"]),
                "coverage": _safe_float(vi.get("coverage", base_w["coverage"]), base_w["coverage"]),
                "drift": _safe_float(vi.get("drift", base_w["drift"]), base_w["drift"]),
                "risk": _safe_float(vi.get("risk", base_w["risk"]), base_w["risk"]),
                "entropy_adj": _safe_float(vi.get("entropy_adj", base_w["entropy_adj"]), base_w["entropy_adj"]),
            }
        )

    if not parsed_variants:
        parsed_variants = [base_w]

    variants = parsed_variants if parallel else [base_w]
    coeffs = {
        "cost_coverage_coeff": _safe_float(action_cfg.get("cost_coverage_coeff", 0.35), 0.35),
        "band_coverage_coeff": _safe_float(action_cfg.get("band_coverage_coeff", 0.45), 0.45),
        "navigate_drift_bias": _safe_float(action_cfg.get("navigate_drift_bias", 0.25), 0.25),
    }
    return base_w, variants, coeffs


@dataclass
class ActionDecisionV21:
    best_action: Dict[str, Any]
    ranked_actions: List[Dict[str, Any]]
    metrics: Dict[str, Any]
    config_used: Dict[str, Any]


def evaluate_actions_v21(
    actions: List[Dict[str, Any]],
    ui_map: Dict[str, Any],
    goal: str = "",
    *,
    parallel: bool = True,
    v21_defaults_path: Optional[Path] = None,
) -> ActionDecisionV21:
    defaults = _load_v21_defaults(v21_defaults_path)
    physics = _ensure_dict(defaults.get("physics_defaults"))

    coverage_target = _safe_float(physics.get("coverage_target", 1.02), 1.02)
    band_upper = _safe_float(physics.get("band_upper", 1.1), 1.1)
    band_lower = _safe_float(physics.get("band_lower", 0.9), 0.9)

    w, variants, coeffs = _resolve_weights_and_variants(defaults=defaults, parallel=parallel)

    metrics = _ensure_dict(ui_map.get("metrics"))
    page = _ensure_dict(ui_map.get("page"))
    nodes = _ensure_list(ui_map.get("nodes"))
    node_by_id = {str(_ensure_dict(n).get("id", "")): _ensure_dict(n) for n in nodes}

    goal_tokens = set(_tokenize(goal))
    coverage = _safe_float(metrics.get("coverage", coverage_target), coverage_target)
    drift = _safe_float(metrics.get("drift", 0.0), 0.0)
    coverage_gap = abs(coverage - coverage_target)
    band_penalty = 0.0 if (band_lower <= coverage <= band_upper) else min(1.0, coverage_gap)

    ranked: List[Dict[str, Any]] = []
    for action in actions:
        a = _ensure_dict(action)
        node_id = str(a.get("node_id", ""))
        node = node_by_id.get(node_id, {})
        labels = _ensure_dict(node.get("semantic_labels"))
        label_text = " ".join(
            [
                str(labels.get("aria_label", "")),
                str(labels.get("title", "")),
                str(labels.get("placeholder", "")),
                str(labels.get("value", "")),
            ]
        )
        action_text = (
            f"{a.get('type', '')} {node.get('text', '')} {node.get('intent', '')} "
            f"{node.get('id', '')} {label_text}"
        ).strip()
        action_tokens = set(_tokenize(action_text))

        overlap = 0.0
        if goal_tokens:
            overlap = len(goal_tokens.intersection(action_tokens)) / max(1, len(goal_tokens))
        semantic_score = _clamp01(overlap)

        node_conf = _safe_float(node.get("confidence", 0.6), 0.6)
        action_conf = _safe_float(a.get("confidence", 0.6), 0.6)
        certainty = _clamp01((node_conf + action_conf) / 2.0)
        entropy_adj = 1.0 - abs((certainty * 2.0) - 1.0)

        action_risk = _risk_penalty(str(a.get("risk_level", "mid")))
        action_cost = min(1.0, _safe_float(a.get("cost_estimate", 0.5), 0.5))

        # coverage は target に近い行動を優遇。高コスト行動は coverage gain を減衰
        coverage_gain = _clamp01(
            1.0
            - min(
                1.0,
                coverage_gap
                + (action_cost * coeffs["cost_coverage_coeff"])
                + (band_penalty * coeffs["band_coverage_coeff"]),
            )
        )
        drift_penalty = _clamp01(
            min(
                1.0,
                drift + (coeffs["navigate_drift_bias"] if a.get("type") == "navigate" else 0.0),
            )
        )

        variant_scores: List[float] = []
        for vw in variants:
            score = (
                vw["semantic"] * semantic_score
                + vw["coverage"] * coverage_gain
                - vw["drift"] * drift_penalty
                - vw["risk"] * action_risk
                + vw["entropy_adj"] * entropy_adj
            )
            variant_scores.append(score)
        final_score = sum(variant_scores) / len(variant_scores)

        ranked.append(
            {
                **a,
                "node_text": str(a.get("node_text", node.get("text", ""))),
                "node_role": str(node.get("role", "unknown")),
                "node_visible": bool(_ensure_dict(node.get("state")).get("visible", True)),
                "node_enabled": (not bool(_ensure_dict(node.get("state")).get("disabled", False))),
                "node_hierarchy": _ensure_dict(node.get("hierarchy")),
                "node_semantic_labels": _ensure_dict(node.get("semantic_labels")),
                "action_intent": str(a.get("action_intent", node.get("intent", "unknown"))),
                "action_target": str(a.get("action_target", "")),
                "intent_confidence": round(_clamp01(_safe_float(a.get("intent_confidence", action_conf), action_conf)), 6),
                "semantic_similarity_goal": round(semantic_score, 6),
                "score": round(final_score, 6),
                "score_features": {
                    "semantic_score": round(semantic_score, 6),
                    "coverage_gain": round(coverage_gain, 6),
                    "drift_penalty": round(drift_penalty, 6),
                    "risk_penalty": round(action_risk, 6),
                    "entropy_adj": round(entropy_adj, 6),
                    "node_confidence": round(node_conf, 6),
                    "action_confidence": round(action_conf, 6),
                },
            }
        )

    ranked.sort(key=lambda x: _safe_float(x.get("score", 0.0), 0.0), reverse=True)
    best = ranked[0] if ranked else {
        "action_id": "act_noop_fallback",
        "node_id": "none",
        "node_text": "",
        "type": "noop",
        "action_intent": "unknown",
        "action_target": "",
        "intent_confidence": 0.0,
        "semantic_similarity_goal": 0.0,
        "score": 0.0,
        "score_features": {},
    }
    return ActionDecisionV21(
        best_action=best,
        ranked_actions=ranked,
        metrics={
            "coverage": coverage,
            "drift": drift,
            "coverage_target": coverage_target,
            "page_url": str(page.get("url", "")),
            "parallel_mode": parallel,
        },
        config_used={
            "weights": w,
            "variants": variants,
            "coefficients": coeffs,
            "coverage_target": coverage_target,
            "band_lower": band_lower,
            "band_upper": band_upper,
            "defaults_path": str(v21_defaults_path or DEFAULT_V21_PATH),
        },
    )


def decide_action_v21(
    ui_map: Dict[str, Any],
    goal: str,
    *,
    parallel: bool = True,
    v21_defaults_path: Optional[Path] = None,
) -> Dict[str, Any]:
    actions = _ensure_list(ui_map.get("actions"))
    decision = evaluate_actions_v21(
        actions=[_ensure_dict(a) for a in actions],
        ui_map=ui_map,
        goal=goal,
        parallel=parallel,
        v21_defaults_path=v21_defaults_path,
    )
    return {
        "best_action": decision.best_action,
        "ranked_actions": decision.ranked_actions,
        "metrics": decision.metrics,
        "config_used": decision.config_used,
    }


def build_action_trace_v21(
    ui_map: Dict[str, Any],
    action: Dict[str, Any],
    decision_metrics: Dict[str, Any],
    *,
    after_state_digest: str = "",
) -> Dict[str, Any]:
    digests = _ensure_dict(ui_map.get("digests"))
    features = _ensure_dict(action.get("score_features"))
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "snap_id": str(ui_map.get("snap_id", "")),
        "state_digest_before": str(digests.get("state_digest", "")),
        "action_id": str(action.get("action_id", "")),
        "node_id": str(action.get("node_id", "")),
        "node_text": str(action.get("node_text", "")),
        "action_type": str(action.get("type", "")),
        "action_intent": str(action.get("action_intent", "unknown")),
        "action_target": str(action.get("action_target", "")),
        "intent_confidence": _safe_float(action.get("intent_confidence", 0.0), 0.0),
        "semantic_similarity_goal": _safe_float(action.get("semantic_similarity_goal", 0.0), 0.0),
        "score": _safe_float(action.get("score", 0.0), 0.0),
        "expected_effect": {
            "coverage_gain": _safe_float(features.get("coverage_gain", 0.0), 0.0),
            "drift_penalty": _safe_float(features.get("drift_penalty", 0.0), 0.0),
            "semantic_score": _safe_float(features.get("semantic_score", 0.0), 0.0),
        },
        "decision_metrics": decision_metrics,
        "state_digest_after": after_state_digest,
    }
