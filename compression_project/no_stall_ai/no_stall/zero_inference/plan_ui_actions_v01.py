from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .action_mini_v01 import compute_action_bias_v01, log_action_bias_v01
from .discovery_mini_v01 import choose_discovery_action_v01
from .goals.ui_goal_map_v01 import goal_success_v01, parse_goal_to_map_v01
from .retry_mini_v01 import evaluate_retry_v01
from .retry_mini_v02 import evaluate_retry_v02
from .retry_mini_v03 import evaluate_retry_v03
from .ranking_engine_v02 import apply_ranking_engine_v02, apply_ranking_engine_v02_diagnostic
from .run_ui_cycle_v21 import run_ui_cycle_v21
from .wait_mini_v01 import evaluate_wait_v01
from .wait_mini_v02 import evaluate_wait_v02, is_wait_ready_v02


StateDict = Dict[str, Any]
ActionDict = Dict[str, Any]
PlanState = Dict[str, Any]
ObserveNextStateFn = Callable[[ActionDict, int, PlanState], Optional[StateDict]]
ExecuteActionFn = Callable[[ActionDict, int, PlanState], Dict[str, Any]]


DEFAULT_V21_PATH = Path("no_stall/reasoning/config/v21_physics_defaults.json")


def _ensure_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    return {}


def _ensure_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return list(value)
    return []


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _tokenize(text: str) -> List[str]:
    return [x for x in str(text).lower().replace("_", " ").replace("-", " ").split() if x]


def _jaccard(a: List[str], b: List[str]) -> float:
    sa = set(a)
    sb = set(b)
    if not sa or not sb:
        return 0.0
    return len(sa.intersection(sb)) / max(1, len(sa.union(sb)))


def _load_modal_resolution_config(v21_defaults_path: Optional[Path]) -> Dict[str, Any]:
    path = v21_defaults_path or DEFAULT_V21_PATH
    raw: Dict[str, Any] = {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            raw = payload
    except Exception:
        raw = {}

    modal_cfg = _ensure_dict(raw.get("modal_resolution_v21"))
    weights = _ensure_dict(modal_cfg.get("weights"))
    strict_close = _ensure_dict(modal_cfg.get("strict_close"))
    return {
        "weights": {
            "semantic": _safe_float(weights.get("semantic", 0.6), 0.6),
            "role": _safe_float(weights.get("role", 0.25), 0.25),
            "hierarchy": _safe_float(weights.get("hierarchy", 0.15), 0.15),
        },
        "positive_synonyms": [str(x).lower() for x in _ensure_list(modal_cfg.get("positive_synonyms"))],
        "negative_synonyms": [str(x).lower() for x in _ensure_list(modal_cfg.get("negative_synonyms"))],
        "strict_close": {
            "enabled": bool(strict_close.get("enabled", True)),
            "allowed_intents": [str(x).lower() for x in _ensure_list(strict_close.get("allowed_intents"))] or [
                "confirm",
                "ok",
                "apply",
            ],
        },
    }


def _apply_ui_map_mini_bias(
    ranked_actions: List[Dict[str, Any]],
    state: Dict[str, Any],
    goal_map: Dict[str, Any],
) -> List[Dict[str, Any]]:
    ui_map_mini = _ensure_dict(state.get("ui_map_mini"))
    query = _ensure_dict(ui_map_mini.get("query"))
    matches = _ensure_list(query.get("matches"))
    if not matches:
        return ranked_actions

    goal_hints = [str(x).lower() for x in _ensure_list(_ensure_dict(goal_map.get("target")).get("node_hints"))]
    reranked: List[Dict[str, Any]] = []
    for raw in ranked_actions:
        action = _ensure_dict(raw)
        base_score = _safe_float(action.get("score", 0.0), 0.0)
        action_role = str(action.get("node_role", "")).lower()
        action_intent = str(action.get("action_intent", "")).lower()
        action_text = str(action.get("node_text", "")).lower()
        best_memory = 0.0
        best_ref: Dict[str, Any] = {}
        for m in matches:
            match = _ensure_dict(m)
            row = _ensure_dict(match.get("row"))
            row_roles = [str(x).lower() for x in _ensure_list(row.get("roles"))]
            row_intents = [str(x).lower() for x in _ensure_list(row.get("action_intents"))]
            row_goal_tokens = [str(x).lower() for x in _ensure_list(row.get("goal_tokens"))]
            match_score = _safe_float(match.get("score", 0.0), 0.0)
            role_sim = 1.0 if (action_role and action_role in row_roles) else 0.0
            intent_sim = 1.0 if (action_intent and action_intent in row_intents) else 0.0
            goal_sim = _jaccard(_tokenize(action_text) + [action_intent], goal_hints + row_goal_tokens)
            memory_score = (0.50 * match_score) + (0.25 * role_sim) + (0.15 * intent_sim) + (0.10 * goal_sim)
            if memory_score > best_memory:
                best_memory = memory_score
                best_ref = {
                    "score": round(match_score, 6),
                    "role_similarity": round(role_sim, 6),
                    "intent_similarity": round(intent_sim, 6),
                    "goal_similarity": round(goal_sim, 6),
                    "structure_features": _ensure_dict(row.get("structure_features")),
                    "source_url": str(row.get("url", "")),
                    "source_goal": str(row.get("goal", "")),
                    "source_snap_id": str(row.get("snap_id", "")),
                }
        bonus = best_memory * 0.35
        action["score_base"] = round(base_score, 6)
        action["ui_map_mini_bias"] = {
            "best_memory_score": round(best_memory, 6),
            "bonus": round(bonus, 6),
            "reference": best_ref,
        }
        action["score"] = round(base_score + bonus, 6)
        reranked.append(action)

    reranked.sort(key=lambda x: _safe_float(x.get("score", 0.0), 0.0), reverse=True)
    return reranked


def _apply_action_mini_bias(
    ranked_actions: List[Dict[str, Any]],
    state: Dict[str, Any],
    goal_map: Dict[str, Any],
) -> List[Dict[str, Any]]:
    ui_map_mini = _ensure_dict(state.get("ui_map_mini"))
    if not bool(ui_map_mini.get("action_mini_enabled", True)):
        return ranked_actions
    if not _ensure_dict(ui_map_mini.get("query")).get("matches"):
        return ranked_actions

    reranked: List[Dict[str, Any]] = []
    for raw in ranked_actions:
        action = _ensure_dict(raw)
        base_score = _safe_float(action.get("score", 0.0), 0.0)
        bias = compute_action_bias_v01(action=action, state=state, goal_map=goal_map)
        delta = _safe_float(bias.get("delta", 0.0), 0.0)
        action["action_mini_bias"] = bias
        action["score_pre_action_mini"] = round(base_score, 6)
        action["score"] = round(base_score + delta, 6)
        reranked.append(action)

    reranked.sort(key=lambda x: _safe_float(x.get("score", 0.0), 0.0), reverse=True)
    return reranked


def _append_jsonl(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _ranking_v02_trace_candidates(ranked_actions: List[Dict[str, Any]], limit: int = 8) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for raw in ranked_actions:
        action = _ensure_dict(raw)
        diag = _ensure_dict(action.get("ranking_v02_diagnostic"))
        if not bool(diag.get("duplicate_mode", False)):
            continue
        rows.append(
            {
                "node_id": str(action.get("node_id", "")),
                "node_text": str(action.get("node_text", "")),
                "action_intent": str(action.get("action_intent", "")),
                "score": round(_safe_float(action.get("score", 0.0), 0.0), 6),
                "predicted_score": round(_safe_float(diag.get("predicted_score", 0.0), 0.0), 6),
                "predicted_delta": round(_safe_float(diag.get("predicted_delta", 0.0), 0.0), 6),
                "reasons": _ensure_list(diag.get("reasons")),
            }
        )
        if len(rows) >= limit:
            break
    return rows


def _is_post_save_confirm_state(ui_signals: Dict[str, Any]) -> bool:
    status_text = str(_ensure_dict(ui_signals).get("status_text", "")).lower()
    save_state = _ensure_dict(_ensure_dict(ui_signals).get("save_settings"))
    save_text = str(save_state.get("text", "")).lower()
    save_aria = str(save_state.get("aria_label", "")).lower()
    return (
        bool(save_state.get("exists", False))
        and bool(save_state.get("visible", False))
        and bool(save_state.get("enabled", False))
        and (
            "review" in status_text
            or "confirm" in status_text
            or "confirm" in save_text
            or "confirm" in save_aria
        )
    )


def _is_inline_confirm_resolved(ui_signals: Dict[str, Any], action: Dict[str, Any]) -> bool:
    action_intent = str(_ensure_dict(action).get("action_intent", "unknown")).lower()
    if action_intent not in {"save", "submit", "confirm"}:
        return False
    status_text = str(_ensure_dict(ui_signals).get("status_text", "")).lower()
    save_state = _ensure_dict(_ensure_dict(ui_signals).get("save_settings"))
    save_text = str(save_state.get("text", "")).lower()
    save_aria = str(save_state.get("aria_label", "")).lower()
    return (
        ("saved and confirmed" in status_text)
        or ("changes saved" in status_text)
        or ("saved" == save_text.strip())
        or ("saved state button" in save_aria)
    )


def _needs_sequence_extra_steps(goal_map: Dict[str, Any], state: Dict[str, Any], pre_steps: List[Dict[str, Any]]) -> bool:
    if pre_steps:
        return True

    goal_hints = {
        str(x).lower()
        for x in _ensure_list(_ensure_dict(goal_map.get("target")).get("node_hints"))
        if str(x).strip()
    }
    if not goal_hints:
        return False

    for raw in _ensure_list(state.get("elements")):
        item = _ensure_dict(raw)
        if bool(item.get("visible", True)):
            continue
        role = str(item.get("type", item.get("role", ""))).lower()
        if role not in {"checkbox", "radio", "input", "select", "combobox"}:
            continue
        text_tokens = set(_tokenize(str(item.get("text", ""))))
        aria_tokens = set(_tokenize(str(item.get("aria_label", ""))))
        if goal_hints.intersection(text_tokens.union(aria_tokens)):
            return True

    return False


def _select_fallback_target(
    next_targets: List[Dict[str, Any]],
    attempted_node_ids: set[str],
) -> Dict[str, Any]:
    for item in next_targets:
        cand = _ensure_dict(item)
        node_id = str(cand.get("node_id", "")).strip()
        if node_id and node_id not in attempted_node_ids:
            return cand
    return _ensure_dict(next_targets[0]) if next_targets else {}


def _state_modal_count(state: Dict[str, Any]) -> int:
    runtime = _ensure_dict(state.get("runtime"))
    if "modal_count" in runtime:
        raw = runtime.get("modal_count", 0)
        try:
            n = int(raw)
        except (TypeError, ValueError):
            n = 0
        return max(0, n)

    # Fallback heuristic from elements.
    elements = _ensure_list(state.get("elements"))
    count = 0
    for e in elements:
        item = _ensure_dict(e)
        t = str(item.get("type", "")).lower()
        txt = str(item.get("text", "")).lower()
        if t in {"modal", "dialog", "popup"} or any(k in txt for k in ("close", "閉じる", "ok", "confirm", "確認")):
            count += 1
    return count


def _state_structure_features_for_retry(state: Dict[str, Any], goal_map: Dict[str, Any]) -> Dict[str, Any]:
    elements = _ensure_list(state.get("elements"))
    goal_hints = {
        str(x).lower()
        for x in _ensure_list(_ensure_dict(goal_map.get("target")).get("node_hints"))
        if str(x).strip()
    }
    goal_intent = str(goal_map.get("intent", "unknown")).lower()
    active_tab = ""
    visible_target_count = 0
    status_text = ""
    for raw in elements:
        item = _ensure_dict(raw)
        role = str(item.get("type", item.get("role", ""))).lower()
        text = str(item.get("text", "")).lower()
        aria_label = str(item.get("aria_label", "")).lower()
        enabled = bool(item.get("enabled", True))
        visible = bool(item.get("visible", True))
        active = bool(item.get("active", False))
        node_intent = str(item.get("intent", "")).lower()
        node_id = str(item.get("id", "")).lower()
        if role == "tab" and active and text:
            active_tab = text
        if (node_id == "status" or "status message" in aria_label) and visible and text:
            status_text = text
        if visible and enabled and role in {"button", "link", "input", "checkbox", "radio", "select", "tab", "combobox"}:
            text_tokens = set(_tokenize(text))
            target_match = False
            if goal_hints and text_tokens.intersection(goal_hints):
                target_match = True
            if goal_intent != "unknown" and node_intent == goal_intent:
                target_match = True
            if target_match:
                visible_target_count += 1
    return {
        "active_tab": active_tab,
        "visible_target_count": int(visible_target_count),
        "status_text": status_text,
    }


def _state_trace_signals(state: Dict[str, Any]) -> Dict[str, Any]:
    runtime = _ensure_dict(state.get("runtime"))
    tracked = _ensure_dict(runtime.get("tracked_nodes"))
    language_select = _ensure_dict(tracked.get("language_select"))
    save_settings = _ensure_dict(tracked.get("save_settings"))
    return {
        "active_tab": str(runtime.get("active_tab", "")),
        "status_text": str(runtime.get("status_text", "")),
        "language_select": {
            "exists": bool(language_select.get("exists", False)),
            "visible": bool(language_select.get("visible", False)),
            "enabled": bool(language_select.get("enabled", False)),
            "text": str(language_select.get("text", "")),
            "aria_label": str(language_select.get("aria_label", "")),
            "value": str(language_select.get("value", "")),
            "option_count": int(_safe_float(language_select.get("option_count", 0), 0)),
        },
        "save_settings": {
            "exists": bool(save_settings.get("exists", False)),
            "visible": bool(save_settings.get("visible", False)),
            "enabled": bool(save_settings.get("enabled", False)),
            "text": str(save_settings.get("text", "")),
            "aria_label": str(save_settings.get("aria_label", "")),
        },
    }


def _planner_state_signature(plan_state: Dict[str, Any]) -> str:
    state = _ensure_dict(plan_state)
    mode = str(state.get("mode", "normal"))
    pre_steps = _ensure_list(state.get("pre_steps"))
    pre_name = str(_ensure_dict(pre_steps[0]).get("name", "none")) if pre_steps else "none"
    target = str(_ensure_dict(state.get("current_target")).get("node_id", "none")) or "none"
    return f"mode={mode}|pre={pre_name}|target={target}"


def _compute_delta_dom(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
    before_signals = _ensure_dict(before)
    after_signals = _ensure_dict(after)
    before_lang = _ensure_dict(before_signals.get("language_select"))
    after_lang = _ensure_dict(after_signals.get("language_select"))
    before_save = _ensure_dict(before_signals.get("save_settings"))
    after_save = _ensure_dict(after_signals.get("save_settings"))

    appeared_nodes: List[str] = []
    disappeared_nodes: List[str] = []
    for node_name, before_node, after_node in (
        ("language_select", before_lang, after_lang),
        ("save_settings", before_save, after_save),
    ):
        before_exists = bool(before_node.get("exists", False))
        after_exists = bool(after_node.get("exists", False))
        if (not before_exists) and after_exists:
            appeared_nodes.append(node_name)
        if before_exists and (not after_exists):
            disappeared_nodes.append(node_name)

    return {
        "active_tab_changed": str(before_signals.get("active_tab", "")) != str(after_signals.get("active_tab", "")),
        "status_text_changed": str(before_signals.get("status_text", "")) != str(after_signals.get("status_text", "")),
        "language_select_exists_changed": bool(before_lang.get("exists", False)) != bool(after_lang.get("exists", False)),
        "language_select_visible_changed": bool(before_lang.get("visible", False)) != bool(after_lang.get("visible", False)),
        "save_settings_exists_changed": bool(before_save.get("exists", False)) != bool(after_save.get("exists", False)),
        "save_settings_enabled_changed": bool(before_save.get("enabled", False)) != bool(after_save.get("enabled", False)),
        "appeared_nodes": appeared_nodes,
        "disappeared_nodes": disappeared_nodes,
    }


def _executor_observation_quality(state: Dict[str, Any]) -> Dict[str, Any]:
    runtime = _ensure_dict(_ensure_dict(state).get("runtime"))
    quality = _ensure_dict(runtime.get("observation_quality"))
    if quality:
        return quality
    tracked = _ensure_dict(runtime.get("tracked_nodes"))
    return {
        "observed_elements": len(_ensure_list(_ensure_dict(state).get("elements"))),
        "modal_count": int(_safe_float(runtime.get("modal_count", 0), 0)),
        "active_tab": str(runtime.get("active_tab", "")),
        "tracked_node_count": len(tracked),
        "missing_tracked_nodes": [key for key, value in tracked.items() if not bool(_ensure_dict(value).get("exists", False))],
    }


def _ui_progress_vector(ui_signals: Dict[str, Any]) -> Dict[str, Any]:
    signals = _ensure_dict(ui_signals)
    tracked_nodes = [
        _ensure_dict(signals.get("language_select")),
        _ensure_dict(signals.get("save_settings")),
    ]
    total = max(1, len(tracked_nodes))
    exists_count = sum(1 for node in tracked_nodes if bool(node.get("exists", False)))
    visible_count = sum(1 for node in tracked_nodes if bool(node.get("visible", False)))
    enabled_count = sum(1 for node in tracked_nodes if bool(node.get("enabled", False)))
    return {
        "tracked_exists_ratio": round(exists_count / total, 6),
        "tracked_visible_ratio": round(visible_count / total, 6),
        "tracked_enabled_ratio": round(enabled_count / total, 6),
        "has_status_text": bool(str(signals.get("status_text", "")).strip()),
        "active_tab_present": bool(str(signals.get("active_tab", "")).strip()),
    }


def _is_waiting_for_settings_subtree(ui_signals: Dict[str, Any]) -> bool:
    signals = _ensure_dict(ui_signals)
    status_text = str(signals.get("status_text", "")).lower()
    language_select = _ensure_dict(signals.get("language_select"))
    save_settings = _ensure_dict(signals.get("save_settings"))
    return (
        ("waiting for settings subtree" in status_text)
        and (not bool(language_select.get("exists", False)))
        and (not bool(save_settings.get("exists", False)))
    )


def _goal_looks_like_settings_subtree_update(goal_map: Dict[str, Any]) -> bool:
    target = _ensure_dict(goal_map.get("target"))
    hints = {
        str(x).lower()
        for x in _ensure_list(target.get("node_hints"))
        if str(x).strip()
    }
    raw_tokens = set(_tokenize(str(goal_map.get("raw_text", ""))))
    bag = hints.union(raw_tokens)
    return bool(bag.intersection({"language", "settings", "japanese", "english", "german", "save", "apply"}))


def _should_wait_for_settings_subtree_general(goal_map: Dict[str, Any], state: Dict[str, Any]) -> bool:
    signals = _state_trace_signals(state)
    if not _is_waiting_for_settings_subtree(signals):
        return False
    return _goal_looks_like_settings_subtree_update(goal_map)


def _poll_for_settings_subtree(
    *,
    state: Dict[str, Any],
    step_idx: int,
    plan_state: PlanState,
    observe_next_state_fn: ObserveNextStateFn,
    max_wait_ms: int = 1000,
    interval_ms: int = 100,
) -> Dict[str, Any]:
    elapsed_ms = 0
    poll_count = 0
    ready = False
    current_state = state
    while elapsed_ms < max_wait_ms:
        time.sleep(interval_ms / 1000.0)
        elapsed_ms += interval_ms
        poll_count += 1
        polled_state = observe_next_state_fn({}, step_idx, plan_state)
        if isinstance(polled_state, dict):
            current_state = polled_state
        polled_signals = _state_trace_signals(current_state)
        if bool(_ensure_dict(polled_signals.get("language_select")).get("exists", False)) or bool(
            _ensure_dict(polled_signals.get("save_settings")).get("exists", False)
        ):
            ready = True
            break
    return {
        "state": current_state,
        "elapsed_ms": elapsed_ms,
        "poll_count": poll_count,
        "ready": ready,
        "max_wait_ms": max_wait_ms,
        "interval_ms": interval_ms,
    }


def _compute_modal_resolution_score(action: Dict[str, Any], modal_cfg: Dict[str, Any]) -> Dict[str, Any]:
    weights = _ensure_dict(modal_cfg.get("weights"))
    w_sem = _safe_float(weights.get("semantic", 0.6), 0.6)
    w_role = _safe_float(weights.get("role", 0.25), 0.25)
    w_hier = _safe_float(weights.get("hierarchy", 0.15), 0.15)
    pos = [str(x).lower() for x in _ensure_list(modal_cfg.get("positive_synonyms"))]
    neg = [str(x).lower() for x in _ensure_list(modal_cfg.get("negative_synonyms"))]

    txt = str(action.get("node_text", "")).lower()
    intent = str(action.get("action_intent", "")).lower()
    role = str(action.get("node_role", "")).lower()
    labels = _ensure_dict(action.get("node_semantic_labels"))
    hierarchy = _ensure_dict(action.get("node_hierarchy"))

    label_text = " ".join(
        [
            str(labels.get("aria_label", "")),
            str(labels.get("title", "")),
            str(labels.get("aria_expanded", "")),
            str(labels.get("aria_checked", "")),
            str(labels.get("placeholder", "")),
            str(labels.get("value", "")),
        ]
    ).lower()
    full_text = f"{txt} {label_text}"
    pos_hits = sum(1 for k in pos if k and k in full_text)
    neg_hits = sum(1 for k in neg if k and k in full_text)
    semantic_match = max(0.0, min(1.0, (pos_hits - (neg_hits * 0.8)) / 3.0))

    role_match = 0.2
    if role == "button":
        role_match = 1.0
    elif role in {"link", "tab"}:
        role_match = 0.6

    parent_tag = str(hierarchy.get("parent_tag", "")).lower()
    depth = int(_safe_float(hierarchy.get("depth", 0), 0))
    hierarchy_match = 0.2
    if parent_tag in {"dialog", "modal"}:
        hierarchy_match = 1.0
    elif depth >= 2:
        hierarchy_match = 0.6

    # Intent prior: modal confirm path
    if intent in {"confirm", "ok", "apply"}:
        semantic_match = min(1.0, semantic_match + 0.25)
    if intent in {"cancel", "no", "dismiss"}:
        semantic_match = max(0.0, semantic_match - 0.4)

    # Visibility / enabled gating
    visible = bool(action.get("node_visible", True))
    enabled = bool(action.get("node_enabled", True))
    gate_penalty = 0.0
    if not visible:
        gate_penalty += 0.5
    if not enabled:
        gate_penalty += 0.5

    base = _safe_float(action.get("score", 0.0), 0.0)
    weighted = (w_sem * semantic_match) + (w_role * role_match) + (w_hier * hierarchy_match)
    final_score = base + weighted - gate_penalty
    return {
        "semantic_match": round(semantic_match, 6),
        "role_match": round(role_match, 6),
        "hierarchy_match": round(hierarchy_match, 6),
        "base_score": round(base, 6),
        "weights": {"semantic": w_sem, "role": w_role, "hierarchy": w_hier},
        "positive_hits": int(pos_hits),
        "negative_hits": int(neg_hits),
        "gate_penalty": round(gate_penalty, 6),
        "final_score": round(final_score, 6),
    }


def _pick_modal_action(ranked_actions: List[Dict[str, Any]], modal_cfg: Dict[str, Any]) -> Dict[str, Any]:
    best: Dict[str, Any] = {}
    best_score = -10_000.0
    best_breakdown: Dict[str, Any] = {}
    for a in ranked_actions:
        action = _ensure_dict(a)
        breakdown = _compute_modal_resolution_score(action, modal_cfg=modal_cfg)
        s = _safe_float(breakdown.get("final_score", 0.0), 0.0)

        if s > best_score:
            best_score = s
            best = action
            best_breakdown = breakdown
    if best:
        best["modal_resolution_score"] = best_breakdown
    return best


def _pick_retry_l2_action(
    ranked_actions: List[Dict[str, Any]],
    goal_intent: str,
    attempted_node_ids: set[str],
    previous_action: Dict[str, Any],
) -> Dict[str, Any]:
    prev_role = str(previous_action.get("node_role", "")).lower()
    prev_depth = int(_safe_float(_ensure_dict(previous_action.get("node_hierarchy")).get("depth", 0), 0))

    def _role_similarity(curr_role: str) -> float:
        curr_role = str(curr_role).lower()
        if not prev_role:
            return 0.5
        if curr_role == prev_role:
            return 1.0
        pair = {curr_role, prev_role}
        if pair == {"button", "link"}:
            return 0.6
        if pair == {"button", "input"}:
            return 0.2
        return 0.35

    best: Dict[str, Any] = {}
    best_score = -10_000.0
    for a in ranked_actions:
        action = _ensure_dict(a)
        node_id = str(action.get("node_id", ""))
        if node_id in attempted_node_ids:
            continue
        action_intent = str(action.get("action_intent", "unknown"))
        if action_intent != goal_intent:
            continue
        sim = _safe_float(action.get("semantic_similarity_goal", 0.0), 0.0)
        if sim < 0.3:
            continue
        role_sim = _role_similarity(str(action.get("node_role", "")))
        depth = int(_safe_float(_ensure_dict(action.get("node_hierarchy")).get("depth", 0), 0))
        depth_gap = abs(depth - prev_depth)
        depth_sim = 0.8 if depth_gap <= 2 else (0.5 if depth_gap <= 4 else 0.2)
        visible = 1.0 if bool(action.get("node_visible", True)) else 0.0
        score = (sim * 0.6) + (role_sim * 0.2) + (depth_sim * 0.1) + (visible * 0.1)
        if score > best_score:
            best_score = score
            best = action
    return best


def _pick_retry_l3_action(
    ranked_actions: List[Dict[str, Any]],
    next_targets: List[Dict[str, Any]],
    attempted_node_ids: set[str],
    goal_map: Dict[str, Any],
) -> Dict[str, Any]:
    hints = [str(x).lower() for x in _ensure_list(_ensure_dict(goal_map.get("target")).get("node_hints"))]
    target_ids = {str(_ensure_dict(t).get("node_id", "")) for t in next_targets if str(_ensure_dict(t).get("node_id", ""))}
    best: Dict[str, Any] = {}
    best_score = -10_000.0
    for a in ranked_actions:
        action = _ensure_dict(a)
        node_id = str(action.get("node_id", ""))
        if node_id in attempted_node_ids:
            continue
        labels = _ensure_dict(action.get("node_semantic_labels"))
        hierarchy = _ensure_dict(action.get("node_hierarchy"))
        role = str(action.get("node_role", "")).lower()
        txt = str(action.get("node_text", "")).lower()
        label_text = " ".join(
            [
                str(labels.get("aria_label", "")),
                str(labels.get("title", "")),
                str(labels.get("placeholder", "")),
                str(labels.get("value", "")),
            ]
        ).lower()
        parent_text = str(hierarchy.get("parent_text", "")).lower()
        parent_tag = str(hierarchy.get("parent_tag", "")).lower()

        keyword_match = 0.0
        if hints:
            bag = set(_tokenize(f"{txt} {label_text} {parent_text}"))
            hh = set(_tokenize(" ".join(hints)))
            keyword_match = len(bag.intersection(hh)) / max(1, len(hh))

        parent_context_match = 0.0
        if any(h in parent_text for h in hints):
            parent_context_match += 0.6
        if parent_tag in {"form", "dialog", "nav"}:
            parent_context_match += 0.4
        parent_context_match = min(1.0, parent_context_match)

        role_priority = 0.2
        if role == "button":
            role_priority = 1.0
        elif role in {"link", "tab"}:
            role_priority = 0.7
        elif role in {"input", "textbox"}:
            role_priority = 0.5

        score = (keyword_match * 0.5) + (parent_context_match * 0.3) + (role_priority * 0.2)
        if node_id in target_ids:
            score += 0.35
        if not bool(action.get("node_visible", True)):
            score -= 0.5
        if not bool(action.get("node_enabled", True)):
            score -= 0.5
        if score > best_score:
            best_score = score
            best = action
    return best


def _pick_exploration_action(
    ranked_actions: List[Dict[str, Any]],
    attempted_node_ids: set[str],
) -> Dict[str, Any]:
    # Prefer navigation-like actions first, then untried highest score.
    best: Dict[str, Any] = {}
    best_score = -10_000.0
    for a in ranked_actions:
        action = _ensure_dict(a)
        node_id = str(action.get("node_id", ""))
        if node_id in attempted_node_ids:
            continue
        a_type = str(action.get("type", ""))
        intent = str(action.get("action_intent", ""))
        visible = bool(action.get("node_visible", True))
        enabled = bool(action.get("node_enabled", True))
        semantic_sim = _safe_float(action.get("semantic_similarity_goal", 0.0), 0.0)
        s = _safe_float(action.get("score", 0.0), 0.0)
        if a_type in {"navigate", "click"} and intent in {"navigate", "search", "edit"}:
            s += 0.5
        s += semantic_sim * 0.25
        if visible:
            s += 0.2
        if enabled:
            s += 0.2
        if s > best_score:
            best_score = s
            best = action
    return best


def _pick_preconfirm_action(
    ranked_actions: List[Dict[str, Any]],
    attempted_node_ids: set[str],
) -> Dict[str, Any]:
    # Before modal appears, prioritize actions likely to open confirmation flow.
    for a in ranked_actions:
        action = _ensure_dict(a)
        node_id = str(action.get("node_id", ""))
        if node_id in attempted_node_ids:
            continue
        intent = str(action.get("action_intent", "")).lower()
        a_type = str(action.get("type", ""))
        text = str(action.get("node_text", "")).lower()
        labels = _ensure_dict(action.get("node_semantic_labels"))
        label_text = " ".join(
            [
                str(labels.get("aria_label", "")),
                str(labels.get("title", "")),
                str(labels.get("value", "")),
            ]
        ).lower()
        if (
            (
                intent in {"save", "submit", "confirm", "ok", "apply"}
                or any(k in f"{text} {label_text}" for k in ("confirm", "ok", "apply", "確認", "適用"))
            )
            and a_type in {"click", "navigate"}
            and bool(action.get("node_visible", True))
        ):
            return action
    return {}


def _detect_pending_changes(state: Dict[str, Any]) -> Dict[str, Any]:
    elements = _ensure_list(state.get("elements"))
    has_save = False
    has_toggle = False
    has_select = False
    has_save_any = False
    has_toggle_any = False
    has_select_any = False
    for e in elements:
        item = _ensure_dict(e)
        text = str(item.get("text", "")).lower()
        aria = str(item.get("aria_label", "")).lower()
        t = str(item.get("type", "")).lower()
        enabled = bool(item.get("enabled", True))
        visible = bool(item.get("visible", True))
        if ("save" in text) or ("save" in aria) or ("保存" in text) or ("適用" in text):
            has_save_any = True
        if enabled and visible and (("save" in text) or ("save" in aria) or ("保存" in text) or ("適用" in text)):
            has_save = True
        if t in {"checkbox", "radio", "toggle"}:
            has_toggle_any = True
        if t in {"checkbox", "radio", "toggle"} and enabled and visible:
            has_toggle = True
        if t in {"select", "combobox"}:
            has_select_any = True
        if t in {"select", "combobox"} and enabled and visible:
            has_select = True
    return {
        "has_save": has_save,
        "has_toggle": has_toggle,
        "has_select": has_select,
        "has_save_any": has_save_any,
        "has_toggle_any": has_toggle_any,
        "has_select_any": has_select_any,
    }


def _infer_pre_steps(goal_map: Dict[str, Any], state: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw_goal = str(goal_map.get("raw_text", ""))
    tokens = set(_tokenize(raw_goal))
    goal_intent = str(goal_map.get("intent", "unknown")).lower()
    pending = _detect_pending_changes(state)
    steps: List[Dict[str, Any]] = []

    confirm_tokens = {
        "confirm",
        "ok",
        "yes",
        "accept",
        "apply",
        "proceed",
        "dialog",
        "確認",
        "確定",
        "同意",
        "適用",
    }
    needs_confirm_path = (goal_intent == "confirm") or bool(tokens.intersection(confirm_tokens))
    needs_toggle = bool(tokens.intersection({"2fa", "two", "factor", "authentication", "toggle", "checkbox"}))
    needs_select = bool(tokens.intersection({"language", "japanese", "english", "german", "select", "dropdown"}))

    if needs_toggle and (pending.get("has_toggle", False) or pending.get("has_toggle_any", False)):
        steps.append({"name": "toggle_prepare", "type": "toggle"})
    if needs_select and (pending.get("has_select", False) or pending.get("has_select_any", False)):
        steps.append({"name": "select_prepare", "type": "select"})
    # v03.1: confirm-family goal は save->modal を必須前処理として扱う
    if needs_confirm_path and (pending.get("has_save", False) or pending.get("has_save_any", False)):
        steps.append({"name": "save_before_confirm", "type": "save"})
    return steps


def _pick_pre_step_action(
    ranked_actions: List[Dict[str, Any]],
    attempted_node_ids: set[str],
    pre_step: Dict[str, Any],
) -> Dict[str, Any]:
    step_type = str(_ensure_dict(pre_step).get("type", "")).lower()
    best: Dict[str, Any] = {}
    best_score = -10_000.0
    for a in ranked_actions:
        action = _ensure_dict(a)
        node_id = str(action.get("node_id", ""))
        if node_id in attempted_node_ids:
            continue
        intent = str(action.get("action_intent", "")).lower()
        role = str(action.get("node_role", "")).lower()
        text = str(action.get("node_text", "")).lower()
        visible = bool(action.get("node_visible", True))
        enabled = bool(action.get("node_enabled", True))
        if not visible or not enabled:
            continue

        s = _safe_float(action.get("score", 0.0), 0.0)
        labels = _ensure_dict(action.get("node_semantic_labels"))
        label_text = " ".join(
            [
                str(labels.get("aria_label", "")),
                str(labels.get("title", "")),
                str(labels.get("placeholder", "")),
                str(labels.get("value", "")),
            ]
        ).lower()

        if step_type == "save":
            if intent in {"save", "submit"}:
                s += 1.0
            if any(k in text for k in ("save", "apply", "保存", "適用")):
                s += 0.7
            if any(k in label_text for k in ("save", "apply", "confirm", "ok", "保存", "適用", "確認")):
                s += 0.5
            if role == "button":
                s += 0.2
        elif step_type == "toggle":
            if intent == "toggle":
                s += 1.0
            if role in {"checkbox", "radio"}:
                s += 0.7
            if any(k in text for k in ("2fa", "two-factor", "authentication", "認証")):
                s += 0.5
            if any(k in label_text for k in ("2fa", "authentication", "認証", "factor")):
                s += 0.4
        elif step_type == "select":
            if role in {"select", "combobox"}:
                s += 1.0
            if str(action.get("type", "")).lower() == "select":
                s += 0.7
            if any(k in text for k in ("japanese", "language", "english", "german", "言語")):
                s += 0.5
            if any(k in label_text for k in ("language", "japanese", "english", "german", "言語")):
                s += 0.4
        else:
            continue

        if s > best_score:
            best_score = s
            best = action
    return best


def plan_ui_actions_v01(
    initial_state: StateDict,
    goal: str,
    *,
    max_steps: int = 8,
    max_retries_per_step: int = 2,
    parallel: bool = True,
    strict: bool = False,
    v21_defaults_path: Optional[Path] = None,
    execute_action_fn: Optional[ExecuteActionFn] = None,
    observe_next_state_fn: Optional[ObserveNextStateFn] = None,
) -> Dict[str, Any]:
    """
    Multi-step UI planning loop (v0.1).

    - `run_ui_cycle_v21` を1ステップ意思決定器として利用
    - success v0.3 (strict/relaxed) を尊重して state を進行
    - execute_action_fn が与えられた場合は decide 後に実行
    - 失敗時は goal_next_targets を使って fallback 候補を保持
    - 実ブラウザ接続は execute_action_fn / observe_next_state_fn で注入
    """
    state: StateDict = _ensure_dict(initial_state)
    modal_cfg = _load_modal_resolution_config(v21_defaults_path=v21_defaults_path)
    goal_map = parse_goal_to_map_v01(goal)
    goal_tokens = set(_tokenize(str(goal)))
    requires_confirmation_goal = bool(
        goal_tokens.intersection({"confirm", "ok", "yes", "accept", "apply", "proceed", "dialog", "確認", "確定", "同意", "適用"})
    )
    confirm_family_intents = {"confirm", "ok", "yes", "accept", "apply", "proceed"}
    goal_intent_raw = str(_ensure_dict(goal_map).get("intent", "unknown")).lower()
    confirm_family_goal = bool(goal_tokens.intersection(confirm_family_intents)) or (goal_intent_raw == "confirm")
    pre_steps = _infer_pre_steps(goal_map=goal_map, state=state)
    needs_sequence_extra_steps = _needs_sequence_extra_steps(goal_map=goal_map, state=state, pre_steps=pre_steps)
    effective_max_steps = max_steps + 2 if needs_sequence_extra_steps else max_steps
    effective_max_retries_per_step = max_retries_per_step + (effective_max_steps - max_steps)
    attempted_node_ids: set[str] = set()
    traces: List[Dict[str, Any]] = []
    ui_map_mini_bias_log_path = ""
    ui_map_mini_cfg = _ensure_dict(state.get("ui_map_mini"))
    ui_map_mini_session_id = str(ui_map_mini_cfg.get("session_id", "")).strip()
    if str(ui_map_mini_cfg.get("bias_log_jsonl", "")).strip():
        ui_map_mini_bias_log_path = str(ui_map_mini_cfg.get("bias_log_jsonl", "")).strip()
    action_mini_log_jsonl = str(ui_map_mini_cfg.get("action_mini_log_jsonl", "")).strip()
    wait_mini_enabled = bool(ui_map_mini_cfg.get("wait_mini_enabled", True))
    wait_mini_log_jsonl = str(ui_map_mini_cfg.get("wait_mini_log_jsonl", "")).strip()
    discovery_mini_enabled = bool(ui_map_mini_cfg.get("discovery_mini_enabled", True))
    discovery_mini_log_jsonl = str(ui_map_mini_cfg.get("discovery_mini_log_jsonl", "")).strip()
    retry_mini_enabled = bool(ui_map_mini_cfg.get("retry_mini_enabled", True))
    retry_mini_log_jsonl = str(ui_map_mini_cfg.get("retry_mini_log_jsonl", "")).strip()

    plan_state: PlanState = {
        "version": "plan_ui_actions_v01",
        "goal": goal,
        "goal_map": goal_map,
        "requires_confirmation_goal": requires_confirmation_goal,
        "status": "running",
        "mode": "normal",
        "step_count": 0,
        "retry_count": 0,
        "retry_level": 0,
        "current_target": {},
        "last_success_mode": "",
        "pre_steps": pre_steps,
        "pre_steps_exclusive": bool(confirm_family_goal),
        "base_max_steps": int(max_steps),
        "effective_max_steps": int(effective_max_steps),
        "extra_step_budget": int(effective_max_steps - max_steps),
        "base_max_retries_per_step": int(max_retries_per_step),
        "effective_max_retries_per_step": int(effective_max_retries_per_step),
    }

    for step_idx in range(1, effective_max_steps + 1):
        modal_count_before = _state_modal_count(state)
        if requires_confirmation_goal and modal_count_before > 0:
            plan_state["mode"] = "modal_resolution"
        elif str(plan_state.get("mode", "")) == "modal_resolution":
            plan_state["mode"] = "normal"

        cycle = run_ui_cycle_v21(
            state=state,
            goal=goal,
            parallel=parallel,
            strict=strict,
            v21_defaults_path=v21_defaults_path,
        )

        decision = _ensure_dict(cycle.get("decision"))
        ranked_actions = [_ensure_dict(x) for x in _ensure_list(decision.get("ranked_actions"))]
        ranked_actions = _apply_ui_map_mini_bias(ranked_actions, state=state, goal_map=goal_map)
        ranked_actions = _apply_action_mini_bias(ranked_actions, state=state, goal_map=goal_map)
        ranked_actions = apply_ranking_engine_v02_diagnostic(
            ranked_actions, state=state, goal_map=goal_map, plan_state=plan_state
        )
        ranked_actions = apply_ranking_engine_v02(
            ranked_actions, state=state, goal_map=goal_map, plan_state=plan_state
        )
        default_action = _ensure_dict(ranked_actions[0]) if ranked_actions else _ensure_dict(decision.get("best_action"))
        cycle_goal_success = _ensure_dict(cycle.get("goal_success"))
        next_targets = [_ensure_dict(x) for x in _ensure_list(cycle.get("goal_next_targets"))]
        goal_intent = str(_ensure_dict(goal_map).get("intent", "unknown"))
        subtree_wait_general_info: Dict[str, Any] = {}

        if (
            observe_next_state_fn is not None
            and wait_mini_enabled
            and not _ensure_list(plan_state.get("pre_steps"))
            and _should_wait_for_settings_subtree_general(goal_map, state)
        ):
            poll_info = _poll_for_settings_subtree(
                state=state,
                step_idx=step_idx,
                plan_state=plan_state,
                observe_next_state_fn=observe_next_state_fn,
            )
            state = _ensure_dict(poll_info.get("state", state))
            subtree_wait_general_info = {
                "should_wait": True,
                "reason": "generalized_waiting_for_settings_subtree",
                "elapsed_ms": int(poll_info.get("elapsed_ms", 0)),
                "poll_count": int(poll_info.get("poll_count", 0)),
                "ready": bool(poll_info.get("ready", False)),
                "stage": "pre_selection",
            }
            if wait_mini_log_jsonl:
                _append_jsonl(
                    Path(wait_mini_log_jsonl),
                    {
                        "version": "v02",
                        "session_id": ui_map_mini_session_id,
                        "goal": goal,
                        "step": step_idx,
                        "action_id": "act_wait_general_subtree",
                        "action_type": "wait",
                        "action_intent": "observe",
                        "wait_reason": str(subtree_wait_general_info.get("reason", "")),
                        "elapsed_ms": int(subtree_wait_general_info.get("elapsed_ms", 0)),
                        "poll_count": int(subtree_wait_general_info.get("poll_count", 0)),
                        "ready": bool(subtree_wait_general_info.get("ready", False)),
                        "stage": "pre_selection",
                    },
                )
            if bool(subtree_wait_general_info.get("ready", False)):
                plan_state["pre_steps"] = _infer_pre_steps(goal_map=goal_map, state=state)
                cycle = run_ui_cycle_v21(
                    state=state,
                    goal=goal,
                    parallel=parallel,
                    strict=strict,
                    v21_defaults_path=v21_defaults_path,
                )
                decision = _ensure_dict(cycle.get("decision"))
                ranked_actions = [_ensure_dict(x) for x in _ensure_list(decision.get("ranked_actions"))]
                ranked_actions = _apply_ui_map_mini_bias(ranked_actions, state=state, goal_map=goal_map)
                ranked_actions = _apply_action_mini_bias(ranked_actions, state=state, goal_map=goal_map)
                ranked_actions = apply_ranking_engine_v02_diagnostic(
                    ranked_actions, state=state, goal_map=goal_map, plan_state=plan_state
                )
                ranked_actions = apply_ranking_engine_v02(
                    ranked_actions, state=state, goal_map=goal_map, plan_state=plan_state
                )
                default_action = _ensure_dict(ranked_actions[0]) if ranked_actions else _ensure_dict(decision.get("best_action"))
                cycle_goal_success = _ensure_dict(cycle.get("goal_success"))
                next_targets = [_ensure_dict(x) for x in _ensure_list(cycle.get("goal_next_targets"))]

        mode = str(plan_state.get("mode", "normal"))
        selected_action: Dict[str, Any] = {}
        active_pre_steps = _ensure_list(plan_state.get("pre_steps"))
        pre_exclusive = bool(plan_state.get("pre_steps_exclusive", False))
        discovery_info = _ensure_dict(
            choose_discovery_action_v01(
                ranked_actions=ranked_actions,
                state=state,
                goal_map=goal_map,
            )
        ) if discovery_mini_enabled else {}
        if discovery_info and modal_count_before == 0:
            selected_action = _ensure_dict(discovery_info.get("override_action"))
            plan_state["mode"] = "discovery"
            mode = "discovery"
        elif requires_confirmation_goal and modal_count_before == 0 and active_pre_steps:
            selected_action = _pick_pre_step_action(
                ranked_actions,
                attempted_node_ids=attempted_node_ids,
                pre_step=_ensure_dict(active_pre_steps[0]),
            )
            # v03.1: pre-step exclusive modeでは、pre-stepが見つかるまで ranking に戻さない
            if selected_action:
                plan_state["mode"] = "pre_step"
                mode = "pre_step"
            elif pre_exclusive:
                plan_state["mode"] = "pre_step_blocked"
                mode = "pre_step_blocked"
                selected_action = {}
                if observe_next_state_fn is not None and wait_mini_enabled:
                    blocked_pre_step = _ensure_dict(active_pre_steps[0])
                    wait_v02_pre_info = evaluate_wait_v02(
                        {"type": "click", "action_intent": "save", "node_id": "save_settings"},
                        _state_trace_signals(state),
                        goal_map,
                        {
                            "pre_step_type": str(blocked_pre_step.get("type", "")),
                            "max_wait_ms": 1000,
                            "interval_ms": 100,
                        },
                    )
                    subtree_wait_ready = False
                    if (
                        not bool(wait_v02_pre_info.get("should_wait", False))
                        and str(blocked_pre_step.get("type", "")).lower() == "save"
                        and _is_waiting_for_settings_subtree(_state_trace_signals(state))
                    ):
                        elapsed_ms = 0
                        max_wait_ms = 1000
                        interval_ms = 100
                        poll_count = 0
                        while elapsed_ms < max_wait_ms:
                            time.sleep(interval_ms / 1000.0)
                            elapsed_ms += interval_ms
                            poll_count += 1
                            polled_state = observe_next_state_fn({}, step_idx, plan_state)
                            if isinstance(polled_state, dict):
                                state = polled_state
                            polled_signals = _state_trace_signals(state)
                            if bool(_ensure_dict(polled_signals.get("language_select")).get("exists", False)) or bool(
                                _ensure_dict(polled_signals.get("save_settings")).get("exists", False)
                            ):
                                subtree_wait_ready = True
                                break
                        wait_v02_pre_info = {
                            "should_wait": True,
                            "reason": "waiting_for_settings_subtree",
                            "max_wait_ms": max_wait_ms,
                            "interval_ms": interval_ms,
                            "elapsed_ms": elapsed_ms,
                            "poll_count": poll_count,
                            "ready": subtree_wait_ready,
                            "stage": "pre_step_blocked",
                        }
                        if wait_mini_log_jsonl:
                            _append_jsonl(
                                Path(wait_mini_log_jsonl),
                                {
                                    "version": "v02",
                                    "session_id": ui_map_mini_session_id,
                                    "goal": goal,
                                    "step": step_idx,
                                    "action_id": "act_wait_pre_step_subtree",
                                    "action_type": "wait",
                                    "action_intent": "save",
                                    "wait_reason": str(wait_v02_pre_info.get("reason", "")),
                                    "elapsed_ms": elapsed_ms,
                                    "poll_count": poll_count,
                                    "ready": bool(wait_v02_pre_info.get("ready", False)),
                                    "stage": "pre_step_blocked",
                                },
                            )
                    if bool(wait_v02_pre_info.get("should_wait", False)):
                        elapsed_ms = 0
                        max_wait_ms = int(_safe_float(wait_v02_pre_info.get("max_wait_ms", 1000), 1000))
                        interval_ms = int(_safe_float(wait_v02_pre_info.get("interval_ms", 100), 100))
                        poll_count = 0
                        while (not subtree_wait_ready) and elapsed_ms < max_wait_ms:
                            if interval_ms > 0:
                                time.sleep(interval_ms / 1000.0)
                                elapsed_ms += interval_ms
                            poll_count += 1
                            polled_state = observe_next_state_fn({}, step_idx, plan_state)
                            if isinstance(polled_state, dict):
                                state = polled_state
                            if is_wait_ready_v02(_state_trace_signals(state), {"type": "click", "action_intent": "save", "node_id": "save_settings"}):
                                break
                        wait_v02_pre_info = {
                            **wait_v02_pre_info,
                            "elapsed_ms": elapsed_ms,
                            "poll_count": poll_count,
                            "ready": is_wait_ready_v02(
                                _state_trace_signals(state),
                                {"type": "click", "action_intent": "save", "node_id": "save_settings"},
                            ),
                            "stage": "pre_step_blocked",
                        }
                        if wait_mini_log_jsonl:
                            _append_jsonl(
                                Path(wait_mini_log_jsonl),
                                {
                                    "version": "v02",
                                    "session_id": ui_map_mini_session_id,
                                    "goal": goal,
                                    "step": step_idx,
                                    "action_id": "act_wait_pre_step_save",
                                    "action_type": "wait",
                                    "action_intent": "save",
                                    "wait_reason": str(wait_v02_pre_info.get("reason", "")),
                                    "elapsed_ms": elapsed_ms,
                                    "poll_count": poll_count,
                                    "ready": bool(wait_v02_pre_info.get("ready", False)),
                                    "stage": "pre_step_blocked",
                                },
                            )
                        if bool(wait_v02_pre_info.get("ready", False)):
                            plan_state["pre_steps"] = _infer_pre_steps(goal_map=goal_map, state=state)
                            active_pre_steps = _ensure_list(plan_state.get("pre_steps"))
                            blocked_pre_step = _ensure_dict(active_pre_steps[0]) if active_pre_steps else blocked_pre_step
                            cycle = run_ui_cycle_v21(
                                state=state,
                                goal=goal,
                                parallel=parallel,
                                strict=strict,
                                v21_defaults_path=v21_defaults_path,
                            )
                            decision = _ensure_dict(cycle.get("decision"))
                            ranked_actions = [_ensure_dict(x) for x in _ensure_list(decision.get("ranked_actions"))]
                            ranked_actions = _apply_ui_map_mini_bias(ranked_actions, state=state, goal_map=goal_map)
                            ranked_actions = _apply_action_mini_bias(ranked_actions, state=state, goal_map=goal_map)
                            ranked_actions = apply_ranking_engine_v02_diagnostic(
                                ranked_actions, state=state, goal_map=goal_map, plan_state=plan_state
                            )
                            ranked_actions = apply_ranking_engine_v02(
                                ranked_actions, state=state, goal_map=goal_map, plan_state=plan_state
                            )
                            default_action = _ensure_dict(ranked_actions[0]) if ranked_actions else _ensure_dict(decision.get("best_action"))
                            cycle_goal_success = _ensure_dict(cycle.get("goal_success"))
                            next_targets = [_ensure_dict(x) for x in _ensure_list(cycle.get("goal_next_targets"))]
                            selected_action = _pick_pre_step_action(
                                ranked_actions,
                                attempted_node_ids=attempted_node_ids,
                                pre_step=blocked_pre_step,
                            )
                            if selected_action:
                                plan_state["mode"] = "pre_step"
                                mode = "pre_step"
        elif requires_confirmation_goal and modal_count_before == 0:
            selected_action = _pick_preconfirm_action(ranked_actions, attempted_node_ids=attempted_node_ids)
            if selected_action:
                plan_state["mode"] = "preconfirm"
                mode = "preconfirm"
        elif mode == "modal_resolution":
            selected_action = _pick_modal_action(ranked_actions, modal_cfg=modal_cfg)
        elif mode == "retry_l2":
            selected_action = _pick_retry_l2_action(
                ranked_actions,
                goal_intent=goal_intent,
                attempted_node_ids=attempted_node_ids,
                previous_action=_ensure_dict(plan_state.get("last_action", {})),
            )
        elif mode == "retry_l3":
            selected_action = _pick_retry_l3_action(
                ranked_actions,
                next_targets=next_targets,
                attempted_node_ids=attempted_node_ids,
                goal_map=goal_map,
            )
        elif mode == "exploration":
            selected_action = _pick_exploration_action(ranked_actions, attempted_node_ids=attempted_node_ids)

        # pre-step exclusive中は pre-step が確定するまで default ranking を使わない
        if mode == "pre_step_blocked":
            best_action = {
                "action_id": "act_noop_pre_step_blocked",
                "type": "noop",
                "node_id": "none",
                "node_text": "",
                "action_intent": "unknown",
                "score": -1.0,
            }
        else:
            best_action = selected_action if selected_action else default_action

        action_id = str(best_action.get("action_id", ""))
        node_id = str(best_action.get("node_id", ""))
        if node_id:
            attempted_node_ids.add(node_id)
        plan_state["last_action"] = {
            "node_role": str(best_action.get("node_role", "")),
            "node_hierarchy": _ensure_dict(best_action.get("node_hierarchy")),
        }

        goal_success = _ensure_dict(goal_success_v01(action=best_action, goal_map=goal_map))
        success = bool(goal_success.get("success", False))
        success_mode = str(goal_success.get("success_mode", ""))
        step_trace: Dict[str, Any] = {
            "step": step_idx,
            "action_id": action_id,
            "action_type": str(best_action.get("type", "")),
            "node_id": node_id,
            "node_text": str(best_action.get("node_text", "")),
            "action_intent": str(best_action.get("action_intent", "unknown")),
            "score": best_action.get("score", 0.0),
            "goal_success": goal_success,
            "cycle_goal_success": cycle_goal_success,
            "action_execution": {},
            "state_transition": {},
            "fallback_target": {},
            "retry_count_before": plan_state["retry_count"],
            "mode_before": mode,
            "modal_count_before": modal_count_before,
            "pre_steps_before": _ensure_list(plan_state.get("pre_steps")),
            "ui_signals_before": _state_trace_signals(state),
            "timeline_events": ["dom_capture_before", "candidate_resolution"],
            "planner_state_signature": {
                "before": _planner_state_signature(plan_state),
            },
            "executor_observation_quality_before": _executor_observation_quality(state),
        }
        step_trace["ui_progress_vector_before"] = _ui_progress_vector(step_trace["ui_signals_before"])
        if discovery_info:
            step_trace["discovery_mini"] = discovery_info
        if subtree_wait_general_info:
            step_trace["wait_generalized_subtree"] = subtree_wait_general_info
            step_trace["timeline_events"].append("generalized_subtree_wait")
        if isinstance(best_action.get("ui_map_mini_bias"), dict):
            step_trace["ui_map_mini_bias"] = _ensure_dict(best_action.get("ui_map_mini_bias"))
        if isinstance(best_action.get("action_mini_bias"), dict):
            step_trace["action_mini_bias"] = _ensure_dict(best_action.get("action_mini_bias"))
        ranking_v02_candidates = _ranking_v02_trace_candidates(ranked_actions)
        if ranking_v02_candidates:
            step_trace["ranking_v02_diagnostic_candidates"] = ranking_v02_candidates
        if discovery_info and discovery_mini_log_jsonl:
            _append_jsonl(
                Path(discovery_mini_log_jsonl),
                {
                    "session_id": ui_map_mini_session_id,
                    "goal": goal,
                    "step": step_idx,
                    "reason": str(discovery_info.get("reason", "")),
                    "domain": str(discovery_info.get("domain", "")),
                    "score": _safe_float(discovery_info.get("score", 0.0), 0.0),
                    "override_action_id": str(best_action.get("action_id", "")),
                    "override_node_id": str(best_action.get("node_id", "")),
                    "override_action_type": str(best_action.get("type", "")),
                },
            )

        if ui_map_mini_bias_log_path and isinstance(best_action.get("ui_map_mini_bias"), dict):
            bias = _ensure_dict(best_action.get("ui_map_mini_bias"))
            ref = _ensure_dict(bias.get("reference"))
            structure = _ensure_dict(ui_map_mini_cfg.get("structure_features"))
            source_structure = _ensure_dict(_ensure_dict(ref).get("structure_features"))
            _append_jsonl(
                Path(ui_map_mini_bias_log_path),
                {
                    "session_id": ui_map_mini_session_id,
                    "goal": goal,
                    "step": step_idx,
                    "mode": mode,
                    "action_id": action_id,
                    "action_type": str(best_action.get("type", "")),
                    "action_intent": str(best_action.get("action_intent", "unknown")),
                    "node_id": node_id,
                    "node_text": str(best_action.get("node_text", "")),
                    "score_base": _safe_float(best_action.get("score_base", best_action.get("score", 0.0)), 0.0),
                    "score_final": _safe_float(best_action.get("score", 0.0), 0.0),
                    "ui_map_bonus": _safe_float(bias.get("bonus", 0.0), 0.0),
                    "ui_map_best_memory_score": _safe_float(bias.get("best_memory_score", 0.0), 0.0),
                    "goal_similarity": _safe_float(ref.get("goal_similarity", 0.0), 0.0),
                    "role_similarity": _safe_float(ref.get("role_similarity", 0.0), 0.0),
                    "intent_similarity": _safe_float(ref.get("intent_similarity", 0.0), 0.0),
                    "source_url": str(ref.get("source_url", "")),
                    "source_goal": str(ref.get("source_goal", "")),
                    "source_snap_id": str(ref.get("source_snap_id", "")),
                    "modal_depth": int(_safe_float(structure.get("modal_depth", 0), 0)),
                    "visible_target_count": int(_safe_float(structure.get("visible_target_count", 0), 0)),
                    "tab_count": int(_safe_float(structure.get("tab_count", 0), 0)),
                    "active_tab": str(structure.get("active_tab", "")),
                    "delayed_load_flag": bool(structure.get("delayed_load_flag", False)),
                    "source_modal_depth": int(_safe_float(source_structure.get("modal_depth", 0), 0)),
                    "source_visible_target_count": int(
                        _safe_float(source_structure.get("visible_target_count", 0), 0)
                    ),
                    "source_tab_count": int(_safe_float(source_structure.get("tab_count", 0), 0)),
                    "source_active_tab": str(source_structure.get("active_tab", "")),
                    "source_delayed_load_flag": bool(source_structure.get("delayed_load_flag", False)),
                    "is_first_step": bool(step_idx == 1),
                },
            )
        if action_mini_log_jsonl and isinstance(best_action.get("action_mini_bias"), dict):
            action_bias = _ensure_dict(best_action.get("action_mini_bias"))
            action_features = _ensure_dict(action_bias.get("features"))
            action_policy = _ensure_dict(action_bias.get("policy_info"))
            log_action_bias_v01(
                action_mini_log_jsonl,
                {
                    "session_id": ui_map_mini_session_id,
                    "goal": goal,
                    "step": step_idx,
                    "mode": mode,
                    "action_id": action_id,
                    "action_type": str(best_action.get("type", "")),
                    "action_intent": str(best_action.get("action_intent", "unknown")),
                    "node_id": node_id,
                    "node_text": str(best_action.get("node_text", "")),
                    "score_base": _safe_float(best_action.get("score_base", best_action.get("score", 0.0)), 0.0),
                    "score_pre_action_mini": _safe_float(best_action.get("score_pre_action_mini", 0.0), 0.0),
                    "score_final": _safe_float(best_action.get("score", 0.0), 0.0),
                    "action_mini_delta": _safe_float(action_bias.get("delta", 0.0), 0.0),
                    "visible_target_count": int(_safe_float(action_features.get("visible_target_count", 0), 0)),
                    "ui_map_bonus": _safe_float(action_features.get("ui_map_bonus", 0.0), 0.0),
                    "best_memory_score": _safe_float(action_features.get("best_memory_score", 0.0), 0.0),
                    "goal_similarity": _safe_float(action_features.get("goal_similarity", 0.0), 0.0),
                    "goal_intent": str(action_features.get("goal_intent", "unknown")),
                    "reason": _ensure_list(action_policy.get("reason")),
                    "confidence": _safe_float(action_policy.get("confidence", 0.0), 0.0),
                    "is_first_step": bool(step_idx == 1),
                },
            )

        wait_v02_info: Dict[str, Any] = {}
        if execute_action_fn is not None and observe_next_state_fn is not None and wait_mini_enabled:
            wait_v02_info = evaluate_wait_v02(
                best_action,
                _state_trace_signals(state),
                goal_map,
                {
                    "max_wait_ms": 1000,
                    "interval_ms": 100,
                },
            )
            if bool(wait_v02_info.get("should_wait", False)):
                elapsed_ms = 0
                max_wait_ms = int(_safe_float(wait_v02_info.get("max_wait_ms", 1000), 1000))
                interval_ms = int(_safe_float(wait_v02_info.get("interval_ms", 100), 100))
                poll_count = 0
                while elapsed_ms < max_wait_ms:
                    if interval_ms > 0:
                        time.sleep(interval_ms / 1000.0)
                        elapsed_ms += interval_ms
                    poll_count += 1
                    polled_state = observe_next_state_fn(best_action, step_idx, plan_state)
                    if isinstance(polled_state, dict):
                        state = polled_state
                    if is_wait_ready_v02(_state_trace_signals(state), best_action):
                        break
                wait_v02_info = {
                    **wait_v02_info,
                    "elapsed_ms": elapsed_ms,
                    "poll_count": poll_count,
                    "ready": is_wait_ready_v02(_state_trace_signals(state), best_action),
                }
                if wait_mini_log_jsonl:
                    _append_jsonl(
                        Path(wait_mini_log_jsonl),
                        {
                            "version": "v02",
                            "session_id": ui_map_mini_session_id,
                            "goal": goal,
                            "step": step_idx,
                            "action_id": action_id,
                            "action_type": str(best_action.get("type", "")),
                            "action_intent": str(best_action.get("action_intent", "unknown")),
                            "wait_reason": str(wait_v02_info.get("reason", "")),
                            "elapsed_ms": elapsed_ms,
                            "poll_count": poll_count,
                            "ready": bool(wait_v02_info.get("ready", False)),
                        },
                    )
        if wait_v02_info:
            step_trace["wait_mini_v02"] = wait_v02_info

        # 実行器がある場合はアクションを実行
        exec_ok = True
        ui_structure_before = _state_structure_features_for_retry(state, goal_map)
        if execute_action_fn is not None:
            exec_result = _ensure_dict(execute_action_fn(best_action, step_idx, plan_state))
            step_trace["action_execution"] = exec_result
            exec_ok = bool(exec_result.get("ok", False))

        # 実行後に観測器がある場合は毎ステップ状態更新
        if observe_next_state_fn is not None:
            next_state = observe_next_state_fn(best_action, step_idx, plan_state)
            if isinstance(next_state, dict):
                state = next_state
                step_trace["state_transition"] = {"updated": True}
            else:
                step_trace["state_transition"] = {"updated": False}

        # 実行失敗時は成功に入れない
        if execute_action_fn is not None and not exec_ok:
            success = False
            success_mode = "execution_failed"
            step_trace["goal_success"] = {
                **goal_success,
                "success": False,
                "success_mode": "execution_failed",
            }

        if execute_action_fn is not None and wait_mini_enabled and not success:
            wait_error_type = str(_ensure_dict(step_trace.get("action_execution")).get("error_type", "")).strip().lower()
            if not wait_error_type:
                action_type = str(best_action.get("type", "")).lower()
                if action_type == "select":
                    wait_error_type = "language_delay"
                elif modal_count_before > 0 and _state_modal_count(state) == modal_count_before:
                    wait_error_type = "modal_transition"
            wait_info = evaluate_wait_v01(
                {
                    "success": bool(success),
                    "error_type": wait_error_type,
                    "ok": bool(exec_ok),
                },
                state,
                {
                    "wait_count": 0,
                    "max_waits": 1,
                    "session_id": ui_map_mini_session_id,
                },
            )
            step_trace["wait_mini"] = _ensure_dict(wait_info)
            if bool(wait_info.get("should_wait", False)):
                wait_ms = int(_safe_float(wait_info.get("wait_ms", 0), 0))
                if wait_mini_log_jsonl:
                    _append_jsonl(
                        Path(wait_mini_log_jsonl),
                        {
                            "session_id": ui_map_mini_session_id,
                            "goal": goal,
                            "step": step_idx,
                            "action_id": action_id,
                            "action_type": str(best_action.get("type", "")),
                            "action_intent": str(best_action.get("action_intent", "unknown")),
                            "error_type": wait_error_type,
                            "wait_ms": wait_ms,
                            "wait_reason": str(wait_info.get("reason", "")),
                        },
                    )
                if wait_ms > 0:
                    time.sleep(wait_ms / 1000.0)
                wait_exec_result = _ensure_dict(execute_action_fn(best_action, step_idx, plan_state))
                wait_exec_result["waited_once"] = True
                step_trace["wait_action_execution"] = wait_exec_result
                exec_ok = bool(wait_exec_result.get("ok", False))
                if observe_next_state_fn is not None:
                    wait_next_state = observe_next_state_fn(best_action, step_idx, plan_state)
                    if isinstance(wait_next_state, dict):
                        state = wait_next_state
                        step_trace["state_transition"] = {"updated": True, "waited": True}
                goal_success = _ensure_dict(goal_success_v01(action=best_action, goal_map=goal_map))
                success = bool(goal_success.get("success", False))
                success_mode = str(goal_success.get("success_mode", ""))
                step_trace["goal_success_after_wait"] = goal_success
                if not exec_ok:
                    success = False
                    success_mode = "execution_failed_after_wait"

        if execute_action_fn is not None and retry_mini_enabled and not success:
            retry_v03_info = evaluate_retry_v03(
                best_action,
                {
                    "success": bool(success),
                    "ok": bool(exec_ok),
                },
                ui_structure_before,
                _state_structure_features_for_retry(state, goal_map),
                {
                    "retry_count": int(plan_state.get("retry_count", 0)),
                    "max_retries_tab": 1,
                    "session_id": ui_map_mini_session_id,
                },
            )
            step_trace["retry_mini_v03"] = _ensure_dict(retry_v03_info)
            if bool(retry_v03_info.get("should_retry", False)):
                wait_ms = int(_safe_float(retry_v03_info.get("wait_ms", 0), 0))
                if retry_mini_log_jsonl:
                    _append_jsonl(
                        Path(retry_mini_log_jsonl),
                        {
                            "session_id": ui_map_mini_session_id,
                            "goal": goal,
                            "step": step_idx,
                            "action_id": action_id,
                            "action_type": str(best_action.get("type", "")),
                            "action_intent": str(best_action.get("action_intent", "unknown")),
                            "error_type": str(retry_v03_info.get("reason", "")),
                            "retry": True,
                            "wait_ms": wait_ms,
                            "retry_version": "v03",
                            "ui_before": ui_structure_before,
                            "ui_after": _state_structure_features_for_retry(state, goal_map),
                        },
                    )
                if wait_ms > 0:
                    time.sleep(wait_ms / 1000.0)
                retry_exec_result = _ensure_dict(execute_action_fn(best_action, step_idx, plan_state))
                retry_exec_result["retried_once"] = True
                retry_exec_result["retry_version"] = "v03"
                step_trace["retry_v03_action_execution"] = retry_exec_result
                exec_ok = bool(retry_exec_result.get("ok", False))
                if observe_next_state_fn is not None:
                    retry_next_state = observe_next_state_fn(best_action, step_idx, plan_state)
                    if isinstance(retry_next_state, dict):
                        state = retry_next_state
                        step_trace["state_transition"] = {"updated": True, "retried": True, "retry_version": "v03"}
                goal_success = _ensure_dict(goal_success_v01(action=best_action, goal_map=goal_map))
                success = bool(goal_success.get("success", False))
                success_mode = str(goal_success.get("success_mode", ""))
                step_trace["goal_success_after_retry_v03"] = goal_success
                if not exec_ok:
                    success = False
                    success_mode = "execution_failed_after_retry_v03"

        if execute_action_fn is not None and retry_mini_enabled and not success:
            retry_v02_action_type = str(best_action.get("type", "")).lower()
            retry_v02_node_role = str(best_action.get("node_role", "")).lower()
            retry_v02_intent = str(best_action.get("action_intent", "unknown")).lower()
            retry_v02_candidates = {"open", "navigate", "toggle"}
            ui_structure_after = _state_structure_features_for_retry(state, goal_map)
            retry_v02_applicable = (
                retry_v02_action_type == "click"
                and (
                    retry_v02_node_role == "tab"
                    or retry_v02_intent in retry_v02_candidates
                    or ui_structure_before.get("active_tab")
                    or ui_structure_after.get("active_tab")
                )
            )
            retry_v02_info = {
                "should_retry": False,
                "reason": "not_applicable",
                "wait_ms": 0,
            }
            if retry_v02_applicable:
                retry_v02_info = evaluate_retry_v02(
                    {
                        "success": bool(success),
                        "ok": bool(exec_ok),
                    },
                    ui_structure_before,
                    ui_structure_after,
                    {
                        "retry_count": int(plan_state.get("retry_count", 0)),
                        "max_retries": 1,
                        "session_id": ui_map_mini_session_id,
                    },
                )
            step_trace["retry_mini_v02"] = _ensure_dict(retry_v02_info)
            if bool(retry_v02_info.get("should_retry", False)):
                wait_ms = int(_safe_float(retry_v02_info.get("wait_ms", 0), 0))
                if retry_mini_log_jsonl:
                    _append_jsonl(
                        Path(retry_mini_log_jsonl),
                        {
                            "session_id": ui_map_mini_session_id,
                            "goal": goal,
                            "step": step_idx,
                            "action_id": action_id,
                            "action_type": str(best_action.get("type", "")),
                            "action_intent": str(best_action.get("action_intent", "unknown")),
                            "error_type": str(retry_v02_info.get("reason", "")),
                            "retry": True,
                            "wait_ms": wait_ms,
                            "retry_version": "v02",
                            "ui_before": ui_structure_before,
                            "ui_after": ui_structure_after,
                        },
                    )
                if wait_ms > 0:
                    time.sleep(wait_ms / 1000.0)
                retry_exec_result = _ensure_dict(execute_action_fn(best_action, step_idx, plan_state))
                retry_exec_result["retried_once"] = True
                retry_exec_result["retry_version"] = "v02"
                step_trace["retry_v02_action_execution"] = retry_exec_result
                exec_ok = bool(retry_exec_result.get("ok", False))
                if observe_next_state_fn is not None:
                    retry_next_state = observe_next_state_fn(best_action, step_idx, plan_state)
                    if isinstance(retry_next_state, dict):
                        state = retry_next_state
                        step_trace["state_transition"] = {"updated": True, "retried": True, "retry_version": "v02"}
                goal_success = _ensure_dict(goal_success_v01(action=best_action, goal_map=goal_map))
                success = bool(goal_success.get("success", False))
                success_mode = str(goal_success.get("success_mode", ""))
                step_trace["goal_success_after_retry_v02"] = goal_success
                if not exec_ok:
                    success = False
                    success_mode = "execution_failed_after_retry_v02"

        if execute_action_fn is not None and retry_mini_enabled and not success:
            retry_error_type = str(_ensure_dict(step_trace.get("action_execution")).get("error_type", "")).strip().lower()
            if not retry_error_type and exec_ok:
                action_intent = str(best_action.get("action_intent", "unknown")).lower()
                if requires_confirmation_goal and action_intent == "save":
                    retry_error_type = "missing_confirm_button"
                elif action_intent in {"save", "confirm", "toggle", "open", "navigate"}:
                    retry_error_type = "no_effect"
            retry_info = evaluate_retry_v01(
                {
                    "success": bool(success),
                    "error_type": retry_error_type,
                    "ok": bool(exec_ok),
                },
                state,
                {
                    "retry_count": int(plan_state.get("retry_count", 0)),
                    "max_retries": 1,
                    "session_id": ui_map_mini_session_id,
                },
            )
            step_trace["retry_mini"] = _ensure_dict(retry_info)
            if bool(retry_info.get("should_retry", False)):
                wait_ms = int(_safe_float(retry_info.get("wait_ms", 0), 0))
                if retry_mini_log_jsonl:
                    _append_jsonl(
                        Path(retry_mini_log_jsonl),
                        {
                            "session_id": ui_map_mini_session_id,
                            "goal": goal,
                            "step": step_idx,
                            "action_id": action_id,
                            "action_type": str(best_action.get("type", "")),
                            "action_intent": str(best_action.get("action_intent", "unknown")),
                            "error_type": retry_error_type,
                            "retry": True,
                            "wait_ms": wait_ms,
                        },
                    )
                if wait_ms > 0:
                    time.sleep(wait_ms / 1000.0)
                retry_exec_result = _ensure_dict(execute_action_fn(best_action, step_idx, plan_state))
                retry_exec_result["retried_once"] = True
                step_trace["retry_action_execution"] = retry_exec_result
                exec_ok = bool(retry_exec_result.get("ok", False))
                if observe_next_state_fn is not None:
                    retry_next_state = observe_next_state_fn(best_action, step_idx, plan_state)
                    if isinstance(retry_next_state, dict):
                        state = retry_next_state
                        step_trace["state_transition"] = {"updated": True, "retried": True}
                goal_success = _ensure_dict(goal_success_v01(action=best_action, goal_map=goal_map))
                success = bool(goal_success.get("success", False))
                success_mode = str(goal_success.get("success_mode", ""))
                step_trace["goal_success_after_retry"] = goal_success
                if not exec_ok:
                    success = False
                    success_mode = "execution_failed_after_retry"

        # modal_resolution は通常の goal_success と別に、modalが減ったかで成功扱い可能
        modal_count_after = _state_modal_count(state)
        modal_resolved = bool(mode == "modal_resolution" and modal_count_after < modal_count_before)
        step_trace["modal_count_after"] = modal_count_after
        ui_signals_after_now = _state_trace_signals(state)
        step_trace["delta_dom"] = _compute_delta_dom(step_trace["ui_signals_before"], ui_signals_after_now)
        step_trace["executor_observation_quality_after"] = _executor_observation_quality(state)
        step_trace["ui_progress_vector_after"] = _ui_progress_vector(ui_signals_after_now)
        if bool(_ensure_list(_ensure_dict(step_trace.get("delta_dom")).get("appeared_nodes"))):
            step_trace["timeline_events"].append("subtree_appeared")
        if bool(_ensure_dict(step_trace.get("delta_dom")).get("status_text_changed", False)):
            step_trace["timeline_events"].append("status_text_changed")

        if requires_confirmation_goal and exec_ok and _is_inline_confirm_resolved(ui_signals_after_now, best_action):
            success = True
            success_mode = "inline_confirm_resolved"
            step_trace["goal_success"] = {
                **goal_success,
                "success": True,
                "success_mode": success_mode,
            }

        # v03.1 safety gate:
        # confirm-family goal は modal_resolution でのみ成功判定を許可する
        if requires_confirmation_goal and mode != "modal_resolution" and success and success_mode != "inline_confirm_resolved":
            success = False
            success_mode = "pending_confirmation"
            step_trace["goal_success"] = {
                **goal_success,
                "success": False,
                "success_mode": "pending_confirmation",
            }

        # v03.1 safety gate:
        # confirm-family goal で modal が出現していない場合は成功扱いしない
        if (
            requires_confirmation_goal
            and modal_count_before == 0
            and modal_count_after == 0
            and success
            and success_mode != "inline_confirm_resolved"
        ):
            success = False
            success_mode = "no_modal_enter"
            step_trace["goal_success"] = {
                **goal_success,
                "success": False,
                "success_mode": "no_modal_enter",
            }

        if mode == "modal_resolution":
            step_trace["modal_resolution_score"] = _ensure_dict(best_action.get("modal_resolution_score"))
            # modal mode では goal_success(confirm_gate等)をそのまま成功扱いしない
            success = False
            success_mode = "modal_pending"
            strict_cfg = _ensure_dict(modal_cfg.get("strict_close"))
            strict_enabled = bool(strict_cfg.get("enabled", True))
            allowed_intents = {str(x).lower() for x in _ensure_list(strict_cfg.get("allowed_intents"))}
            action_intent = str(best_action.get("action_intent", "unknown")).lower()
            strict_modal_success = bool(
                modal_resolved
                and exec_ok
                and ((not strict_enabled) or (action_intent in allowed_intents))
            )
            if strict_modal_success:
                success = True
                success_mode = "modal_resolved_strict"
            elif modal_resolved and exec_ok:
                success = False
                success_mode = "modal_resolved_but_intent_rejected"
            step_trace["goal_success"] = {
                **goal_success,
                "success": bool(success),
                "success_mode": success_mode,
                "strict_modal_close": bool(strict_modal_success),
            }

        # pre-step mode: execution succeeded -> consume one pre-step
        if mode == "pre_step" and exec_ok:
            curr_pre = _ensure_list(plan_state.get("pre_steps"))
            if curr_pre:
                plan_state["pre_steps"] = curr_pre[1:]
            step_trace["pre_step_consumed"] = True
            # pre-step が残っている間は exclusive 維持
            if _ensure_list(plan_state.get("pre_steps")):
                plan_state["pre_steps_exclusive"] = True
            else:
                plan_state["pre_steps_exclusive"] = False
        else:
            step_trace["pre_step_consumed"] = False

        # post-save replan v01:
        # save 後に同一ノードが confirm に relabel された場合、同じ node を再選択できるようにする。
        action_intent_after = str(best_action.get("action_intent", "unknown")).lower()
        if (
            exec_ok
            and requires_confirmation_goal
            and action_intent_after in {"save", "submit"}
            and _is_post_save_confirm_state(ui_signals_after_now)
        ):
            if node_id:
                attempted_node_ids.discard(node_id)
            plan_state["pre_steps"] = []
            plan_state["pre_steps_exclusive"] = False
            plan_state["mode"] = "preconfirm"
            plan_state["current_target"] = {}
            step_trace["post_save_replan"] = {
                "enabled": True,
                "reason": "save_relabelled_to_confirm",
                "released_node_id": node_id,
            }
            step_trace["timeline_events"].append("post_save_replan")
        else:
            step_trace["post_save_replan"] = {
                "enabled": False,
                "reason": "",
                "released_node_id": "",
            }

        if success:
            plan_state["status"] = "success"
            plan_state["step_count"] = step_idx
            plan_state["retry_count"] = 0
            plan_state["retry_level"] = 0
            plan_state["mode"] = "normal"
            plan_state["last_success_mode"] = success_mode
            plan_state["current_target"] = {}
            step_trace["mode_after"] = str(plan_state.get("mode", "normal"))
            step_trace["pre_steps_after"] = _ensure_list(plan_state.get("pre_steps"))
            step_trace["ui_signals_after"] = _state_trace_signals(state)
            step_trace["planner_state_signature"]["after"] = _planner_state_signature(plan_state)
            traces.append(step_trace)
            break

        # success していない場合は fallback 候補を計算
        fallback_target = _select_fallback_target(next_targets=next_targets, attempted_node_ids=attempted_node_ids)
        step_trace["fallback_target"] = fallback_target
        plan_state["current_target"] = fallback_target

        plan_state["retry_count"] = int(plan_state.get("retry_count", 0)) + 1
        plan_state["retry_level"] = int(plan_state.get("retry_level", 0)) + 1

        # v02 retry mode transitions
        rl = int(plan_state.get("retry_level", 0))
        if mode == "modal_resolution":
            # modal中はmodal解決を継続。消えていれば通常retryへ戻す
            if modal_count_after > 0:
                plan_state["mode"] = "modal_resolution"
            else:
                plan_state["mode"] = "retry_l1"
        elif mode == "pre_step":
            # pre-step 実行後は通常判断に戻し、必要なら次ステップで pre_steps を続行
            if bool(_ensure_dict(step_trace.get("post_save_replan")).get("enabled", False)):
                plan_state["mode"] = "preconfirm"
            elif _ensure_list(plan_state.get("pre_steps")):
                plan_state["mode"] = "pre_step"
            else:
                plan_state["mode"] = "normal"
        elif mode == "pre_step_blocked":
            # exclusive pre-step が見つからない場合は探索へ退避（default rankingには戻さない）
            plan_state["mode"] = "exploration"
        elif rl <= 1:
            plan_state["mode"] = "retry_l1"
        elif rl == 2:
            plan_state["mode"] = "retry_l2"
        elif rl == 3:
            plan_state["mode"] = "retry_l3"
        else:
            plan_state["mode"] = "exploration"
        step_trace["mode_after"] = str(plan_state.get("mode", "normal"))
        step_trace["pre_steps_after"] = _ensure_list(plan_state.get("pre_steps"))
        step_trace["ui_signals_after"] = _state_trace_signals(state)
        step_trace["planner_state_signature"]["after"] = _planner_state_signature(plan_state)
        traces.append(step_trace)

        if plan_state["retry_count"] > effective_max_retries_per_step:
            plan_state["status"] = "failed"
            plan_state["step_count"] = step_idx
            break
        if observe_next_state_fn is not None and not step_trace["state_transition"].get("updated", False):
            plan_state["status"] = "failed_no_state_transition"
            plan_state["step_count"] = step_idx
            break

    else:
        # forループを完走したが成功していない
        if plan_state["status"] == "running":
            plan_state["status"] = "max_steps_reached"
            plan_state["step_count"] = effective_max_steps

    return {
        "plan_state": plan_state,
        "traces": traces,
        "attempted_node_ids": sorted(attempted_node_ids),
        "final_state": state,
    }
