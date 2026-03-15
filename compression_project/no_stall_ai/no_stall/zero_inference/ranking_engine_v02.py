from __future__ import annotations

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


def _tokenize(text: str) -> List[str]:
    return [x for x in str(text).lower().replace("_", " ").replace("-", " ").split() if x]


def _is_save_like(action: Dict[str, Any]) -> bool:
    intent = str(action.get("action_intent", "")).lower()
    node_id = str(action.get("node_id", "")).lower()
    text = str(action.get("node_text", "")).lower()
    labels = _ensure_dict(action.get("node_semantic_labels"))
    label_text = " ".join(
        [
            str(labels.get("aria_label", "")),
            str(labels.get("title", "")),
            str(labels.get("placeholder", "")),
            str(labels.get("value", "")),
        ]
    ).lower()
    bag = f"{intent} {node_id} {text} {label_text}"
    return intent in {"save", "apply", "submit"} or any(k in bag for k in ("save", "apply", "submit", "保存", "適用"))


def _extract_last_modified_context(plan_state: Dict[str, Any]) -> Dict[str, Any]:
    traces = _ensure_list(_ensure_dict(plan_state).get("traces"))
    for item in reversed(traces):
        trace = _ensure_dict(item)
        intent = str(trace.get("action_intent", "")).lower()
        node_id = str(trace.get("node_id", "")).lower()
        node_text = str(trace.get("node_text", "")).lower()
        if intent in {"select", "toggle", "type", "input"}:
            return {
                "node_id": node_id,
                "node_text": node_text,
                "tokens": _tokenize(f"{node_id} {node_text}"),
            }
    return {"node_id": "", "node_text": "", "tokens": []}


def _is_duplicate_save_phase(
    *,
    state: Dict[str, Any],
    plan_state: Dict[str, Any],
    ranked_actions: List[Dict[str, Any]],
) -> bool:
    active_pre_steps = _ensure_list(plan_state.get("pre_steps"))
    active_pre_step = _ensure_dict(active_pre_steps[0]) if active_pre_steps else {}
    active_pre_step_type = str(active_pre_step.get("type", "")).lower()
    mode = str(plan_state.get("mode", "")).lower()
    runtime = _ensure_dict(state.get("runtime"))
    status_text = str(runtime.get("status_text", "")).lower()

    visible_enabled_save_like = [
        _ensure_dict(a)
        for a in ranked_actions
        if bool(_ensure_dict(a).get("node_visible", True))
        and bool(_ensure_dict(a).get("node_enabled", True))
        and _is_save_like(_ensure_dict(a))
    ]
    if len(visible_enabled_save_like) < 2:
        return False

    if active_pre_step_type == "save":
        return True
    if mode in {"preconfirm", "retry_l3", "exploration"}:
        return True
    if any(k in status_text for k in ("save is available", "changes not applied", "preview refreshed")):
        return True
    return False


def apply_ranking_engine_v02_diagnostic(
    ranked_actions: List[Dict[str, Any]],
    *,
    state: Dict[str, Any],
    goal_map: Dict[str, Any],
    plan_state: Dict[str, Any] | None = None,
) -> List[Dict[str, Any]]:
    runtime = _ensure_dict(state.get("runtime"))
    status_text = str(runtime.get("status_text", "")).lower()
    goal_hints = {
        str(x).lower()
        for x in _ensure_list(_ensure_dict(goal_map.get("target")).get("node_hints"))
        if str(x).strip()
    }
    last_ctx = _extract_last_modified_context(_ensure_dict(plan_state))

    visible_enabled_save_like = [
        _ensure_dict(a)
        for a in ranked_actions
        if bool(_ensure_dict(a).get("node_visible", True))
        and bool(_ensure_dict(a).get("node_enabled", True))
        and _is_save_like(_ensure_dict(a))
    ]
    duplicate_mode = len(visible_enabled_save_like) >= 2

    out: List[Dict[str, Any]] = []
    for raw in ranked_actions:
        action = _ensure_dict(raw)
        diag: Dict[str, Any] = {
            "duplicate_mode": duplicate_mode,
            "base_score": round(_safe_float(action.get("score", 0.0), 0.0), 6),
            "predicted_delta": 0.0,
            "predicted_score": round(_safe_float(action.get("score", 0.0), 0.0), 6),
            "reasons": [],
        }

        if duplicate_mode and _is_save_like(action):
            delta = 0.0
            reasons: List[str] = []
            node_id = str(action.get("node_id", "")).lower()
            node_text = str(action.get("node_text", "")).lower()
            labels = _ensure_dict(action.get("node_semantic_labels"))
            label_text = " ".join(
                [
                    node_text,
                    str(labels.get("aria_label", "")),
                    str(labels.get("title", "")),
                ]
            ).lower()
            hierarchy = _ensure_dict(action.get("node_hierarchy"))
            parent_text = str(hierarchy.get("parent_text", "")).lower()
            parent_tag = str(hierarchy.get("parent_tag", "")).lower()

            if "preview refreshed" in status_text:
                delta -= 0.60
                reasons.append("status_stagnation_penalty")

            if "fake" in node_id:
                delta -= 0.80
                reasons.append("fake_id_penalty")
            if "real" in node_id or node_id == "save_settings":
                delta += 0.65
                reasons.append("real_id_bonus")

            if parent_tag in {"form", "section", "fieldset"}:
                delta += 0.10
                reasons.append("context_container_bonus")

            combined_tokens = set(_tokenize(f"{label_text} {parent_text}"))
            if goal_hints and combined_tokens.intersection(goal_hints):
                delta += 0.08
                reasons.append("goal_context_bonus")

            if last_ctx["tokens"]:
                overlap = len(combined_tokens.intersection(set(last_ctx["tokens"])))
                if overlap > 0:
                    delta += min(0.20, 0.08 * overlap)
                    reasons.append("last_modified_proximity_bonus")

            base_score = _safe_float(action.get("score", 0.0), 0.0)
            diag = {
                "duplicate_mode": True,
                "base_score": round(base_score, 6),
                "predicted_delta": round(delta, 6),
                "predicted_score": round(base_score + delta, 6),
                "status_text": status_text,
                "last_modified_context": last_ctx,
                "reasons": reasons,
            }

        action["ranking_v02_diagnostic"] = diag
        out.append(action)

    return out


def apply_ranking_engine_v02(
    ranked_actions: List[Dict[str, Any]],
    *,
    state: Dict[str, Any],
    goal_map: Dict[str, Any],
    plan_state: Dict[str, Any] | None = None,
) -> List[Dict[str, Any]]:
    plan_state = _ensure_dict(plan_state)
    # Narrow gate: intervene only in duplicate-save disambiguation during generic save phase.
    if not _is_duplicate_save_phase(state=state, plan_state=plan_state, ranked_actions=ranked_actions):
        return ranked_actions

    diagnosed = apply_ranking_engine_v02_diagnostic(
        ranked_actions,
        state=state,
        goal_map=goal_map,
        plan_state=plan_state,
    )

    duplicate_mode = any(
        bool(_ensure_dict(_ensure_dict(a).get("ranking_v02_diagnostic")).get("duplicate_mode", False))
        for a in diagnosed
    )
    if not duplicate_mode:
        return ranked_actions

    out: List[Dict[str, Any]] = []
    for raw in diagnosed:
        action = _ensure_dict(raw)
        diag = _ensure_dict(action.get("ranking_v02_diagnostic"))
        if bool(diag.get("duplicate_mode", False)) and _is_save_like(action):
            action["score_ranking_v02_base"] = round(_safe_float(action.get("score", 0.0), 0.0), 6)
            action["score"] = round(_safe_float(diag.get("predicted_score", action.get("score", 0.0)), 0.0), 6)
            action["ranking_v02"] = {
                "applied": True,
                "predicted_delta": round(_safe_float(diag.get("predicted_delta", 0.0), 0.0), 6),
                "reasons": _ensure_list(diag.get("reasons")),
            }
        out.append(action)

    out.sort(key=lambda x: _safe_float(x.get("score", 0.0), 0.0), reverse=True)
    return out
