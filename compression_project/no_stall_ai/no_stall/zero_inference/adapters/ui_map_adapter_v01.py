from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from ..ui_map_v01 import validate_ui_map_v01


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


def _normalize_role(raw: str) -> str:
    v = (raw or "").strip().lower()
    mapping = {
        "btn": "button",
        "button": "button",
        "input": "input",
        "textbox": "input",
        "text": "text",
        "tab": "tab",
        "section": "section",
        "modal": "modal",
        "link": "link",
        "anchor": "link",
        "checkbox": "checkbox",
        "radio": "radio",
        "select": "select",
        "dropdown": "select",
        "combobox": "select",
        "table": "table",
        "list": "list",
    }
    return mapping.get(v, "unknown")


def _infer_intent(text: str, role: str, goal: str = "") -> str:
    t = str(text).lower()
    if any(k in t for k in ["confirm", "ok", "yes", "accept", "apply", "proceed", "確認", "確定", "同意"]):
        return "confirm"
    if any(k in t for k in ["cancel", "キャンセル"]):
        return "cancel"
    if any(k in t for k in ["save", "保存"]):
        return "save"
    if any(k in t for k in ["delete", "remove", "削除"]):
        return "delete"
    if any(k in t for k in ["search", "検索"]):
        return "search"
    if any(k in t for k in ["submit", "送信"]):
        return "submit"
    if any(k in t for k in ["edit", "更新", "変更"]):
        return "edit"
    # ノード単体で判別不能な場合のみ goal を弱いヒントとして使う
    gt = str(goal).lower()
    if any(k in gt for k in ["save", "保存"]):
        return "save"
    if any(k in gt for k in ["confirm", "ok", "yes", "accept", "apply", "proceed", "確認", "確定", "同意"]):
        return "confirm"
    if role in ("tab", "link"):
        return "navigate"
    if role in ("checkbox", "radio"):
        return "toggle"
    if role == "select":
        return "edit"
    if role == "input":
        return "edit"
    return "unknown"


def _tokenize_text(text: str) -> List[str]:
    return [x for x in str(text).lower().replace("_", " ").replace("-", " ").split() if x]


def _parse_goal(goal: str) -> Dict[str, str]:
    tokens = _tokenize_text(goal)
    intent_vocab = {
        "save": {"save", "保存", "store"},
        "delete": {"delete", "remove", "削除"},
        "navigate": {"open", "go", "navigate", "移動", "開く"},
        "confirm": {"confirm", "ok", "確認"},
        "search": {"search", "find", "検索"},
        "submit": {"submit", "send", "送信"},
        "edit": {"edit", "update", "change", "変更", "更新"},
        "toggle": {"toggle", "switch", "切替", "切り替え"},
        "cancel": {"cancel", "キャンセル"},
    }
    intent = "unknown"
    for key, vocab in intent_vocab.items():
        if any(t in vocab for t in tokens):
            intent = key
            break
    target = " ".join([t for t in tokens if t not in intent_vocab.get(intent, set())]).strip()
    return {"intent": intent, "target": target}


def _semantic_similarity(text_a: str, text_b: str) -> float:
    a = set(_tokenize_text(text_a))
    b = set(_tokenize_text(text_b))
    if not a or not b:
        return 0.0
    inter = len(a.intersection(b))
    denom = max(len(a), len(b))
    return inter / max(1, denom)


def state_digest_v01(state: Dict[str, Any]) -> str:
    payload = json.dumps(state, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _extract_nodes(state: Dict[str, Any], goal: str = "") -> List[Dict[str, Any]]:
    candidates = _ensure_list(state.get("nodes"))
    if not candidates:
        candidates = _ensure_list(state.get("elements"))
    if not candidates:
        ui = _ensure_dict(state.get("ui"))
        candidates = _ensure_list(ui.get("nodes")) or _ensure_list(ui.get("elements"))

    nodes: List[Dict[str, Any]] = []
    for idx, raw in enumerate(candidates):
        item = _ensure_dict(raw)
        role = _normalize_role(
            str(item.get("role") or item.get("type") or item.get("tag") or item.get("kind") or "unknown")
        )
        node_id = str(item.get("id") or item.get("node_id") or f"node_{idx}").strip()
        text = str(item.get("text") or item.get("label") or item.get("name") or "")
        value = item.get("value")
        enabled = bool(item.get("enabled", not bool(item.get("disabled", False))))
        visible = bool(item.get("visible", True))
        loading = bool(item.get("loading", False))
        active = bool(item.get("active", False))
        confidence = _clamp01(_safe_float(item.get("confidence", 0.7), 0.7))
        affordance = _clamp01(
            _safe_float(
                item.get("affordance_score", 0.8 if role in ("button", "input", "tab", "link") else 0.5),
                0.5,
            )
        )
        semantic_group = str(item.get("semantic_group") or item.get("group") or "default").strip() or "default"
        semantic_labels = _ensure_dict(item.get("semantic_labels"))
        if not semantic_labels:
            semantic_labels = {
                "aria_label": str(item.get("aria_label", "")),
                "title": str(item.get("title", "")),
                "placeholder": str(item.get("placeholder", "")),
                "value": str(item.get("value", "")) if item.get("value") is not None else "",
                "input_type": str(item.get("input_type", "")),
                "aria_expanded": str(item.get("aria_expanded", "")),
                "aria_checked": str(item.get("aria_checked", "")),
            }
        # v0.1+ heuristic:
        # divベースのタブUIを role=tab に昇格させる（例: id=tab_general / aria-label="General tab"）
        if role == "unknown":
            aria_label_l = str(semantic_labels.get("aria_label", "")).lower()
            tag_name_l = str(item.get("tag_name", item.get("tag", ""))).lower()
            text_l = str(text).lower()
            node_id_l = node_id.lower()
            if (
                ("tab" in aria_label_l)
                or node_id_l.startswith("tab_")
                or (tag_name_l == "div" and text_l in {"security", "general", "privacy", "settings"})
            ):
                role = "tab"
        hierarchy = _ensure_dict(item.get("hierarchy"))
        if not hierarchy:
            hierarchy = {
                "depth": int(_safe_float(item.get("hierarchy_position", 0), 0)),
                "parent_tag": str(item.get("parent_tag", "")),
                "parent_text": str(item.get("parent_text", "")),
                "siblings": int(_safe_float(item.get("siblings", 0), 0)),
            }
        nodes.append(
            {
                "id": node_id,
                "role": role,
                "intent": _infer_intent(text=text, role=role, goal=goal),
                "text": text,
                "value": value,
                "state": {
                    "active": active,
                    "disabled": (not enabled),
                    "loading": loading,
                    "visible": visible,
                },
                "semantic_group": semantic_group,
                "affordance_score": affordance,
                "confidence": confidence,
                "semantic_labels": semantic_labels,
                "hierarchy": hierarchy,
                "attrs": {
                    "parent_id": str(item.get("parent_id", "")).strip(),
                    "source_type": str(item.get("type") or item.get("tag") or ""),
                    "tag_name": str(item.get("tag_name", item.get("tag", ""))),
                },
            }
        )
    return nodes


def infer_relations_v01(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    relations: List[Dict[str, Any]] = []
    by_group: Dict[str, List[str]] = {}
    node_ids = {str(n.get("id", "")) for n in nodes}

    for node in nodes:
        source = str(node.get("id", ""))
        attrs = _ensure_dict(node.get("attrs"))
        parent_id = str(attrs.get("parent_id", "")).strip()
        if parent_id and parent_id in node_ids:
            relations.append(
                {
                    "source": parent_id,
                    "target": source,
                    "type": "parent_child",
                    "weight": 1.0,
                    "label": "dom_parent",
                }
            )
        group = str(node.get("semantic_group", "default"))
        by_group.setdefault(group, []).append(source)

    # 同一グループは grouping で連結
    for _, ids in by_group.items():
        if len(ids) < 2:
            continue
        root = ids[0]
        for nid in ids[1:]:
            relations.append(
                {
                    "source": root,
                    "target": nid,
                    "type": "grouping",
                    "weight": 0.6,
                    "label": "semantic_group",
                }
            )

    # input -> save/submit は semantic_link
    group_to_inputs: Dict[str, List[Dict[str, Any]]] = {}
    group_to_saves: Dict[str, List[Dict[str, Any]]] = {}
    for node in nodes:
        group = str(node.get("semantic_group", "default"))
        role = str(node.get("role", "unknown"))
        intent = str(node.get("intent", "unknown"))
        if role == "input":
            group_to_inputs.setdefault(group, []).append(node)
        if intent in ("save", "submit", "confirm"):
            group_to_saves.setdefault(group, []).append(node)

    for group, inputs in group_to_inputs.items():
        saves = group_to_saves.get(group, [])
        for i_node in inputs:
            for s_node in saves:
                relations.append(
                    {
                        "source": str(i_node.get("id", "")),
                        "target": str(s_node.get("id", "")),
                        "type": "semantic_link",
                        "weight": 0.8,
                        "label": "input_to_commit",
                    }
                )

    return relations


def infer_actions_v01(nodes: List[Dict[str, Any]], goal: str | None = None) -> List[Dict[str, Any]]:
    goal_text = (goal or "").strip().lower()
    goal_info = _parse_goal(goal_text)
    actions: List[Dict[str, Any]] = []
    for idx, node in enumerate(nodes):
        node_id = str(node.get("id", ""))
        role = str(node.get("role", "unknown"))
        intent = str(node.get("intent", "unknown"))
        node_state = _ensure_dict(node.get("state"))
        disabled = bool(node_state.get("disabled", False))
        visible = bool(node_state.get("visible", True))

        if role in ("button", "tab", "link"):
            action_type = "click" if role != "tab" else "navigate"
            cost = 0.1 if intent in ("save", "confirm", "submit", "navigate") else 0.2
            risk = "mid" if intent in ("delete",) else "low"
            confidence = _safe_float(node.get("confidence", 0.7), 0.7)
            if goal_text and any(k in goal_text for k in [intent, str(node.get("text", "")).lower()]):
                confidence = min(1.0, confidence + 0.1)
                cost = max(0.05, cost - 0.05)
            actions.append(
                {
                    "action_id": f"act_{idx}_{node_id}",
                    "node_id": node_id,
                    "node_text": str(node.get("text", "")),
                    "type": action_type,
                    "action_intent": intent,
                    "action_target": goal_info.get("target", ""),
                    "intent_confidence": _clamp01(confidence),
                    "semantic_similarity_goal": round(_semantic_similarity(str(node.get("text", "")), goal_text), 6),
                    "params": {},
                    "pre_conditions": ["node_visible", "node_not_disabled"],
                    "post_expectations": ["state_transition"],
                    "cost_estimate": round(cost, 4),
                    "risk_level": risk,
                    "confidence": _clamp01(confidence),
                }
            )
        elif role in ("input", "select"):
            actions.append(
                {
                    "action_id": f"act_{idx}_{node_id}",
                    "node_id": node_id,
                    "node_text": str(node.get("text", "")),
                    "type": "input" if role == "input" else "select",
                    "action_intent": intent,
                    "action_target": goal_info.get("target", ""),
                    "intent_confidence": _clamp01(_safe_float(node.get("confidence", 0.7), 0.7)),
                    "semantic_similarity_goal": round(_semantic_similarity(str(node.get("text", "")), goal_text), 6),
                    "params": {"value": "<auto>"},
                    "pre_conditions": ["node_visible", "node_not_disabled"],
                    "post_expectations": ["value_changed"],
                    "cost_estimate": 0.15,
                    "risk_level": "low",
                    "confidence": _clamp01(_safe_float(node.get("confidence", 0.7), 0.7)),
                }
            )
        elif role in ("checkbox", "radio"):
            actions.append(
                {
                    "action_id": f"act_{idx}_{node_id}",
                    "node_id": node_id,
                    "node_text": str(node.get("text", "")),
                    "type": "toggle",
                    "action_intent": intent,
                    "action_target": goal_info.get("target", ""),
                    "intent_confidence": _clamp01(_safe_float(node.get("confidence", 0.65), 0.65)),
                    "semantic_similarity_goal": round(_semantic_similarity(str(node.get("text", "")), goal_text), 6),
                    "params": {},
                    "pre_conditions": ["node_visible", "node_not_disabled"],
                    "post_expectations": ["checked_changed"],
                    "cost_estimate": 0.12,
                    "risk_level": "low",
                    "confidence": _clamp01(_safe_float(node.get("confidence", 0.65), 0.65)),
                }
            )

        # 可視/有効条件が悪いものは confidence を落とす
        if actions:
            if disabled or (not visible):
                actions[-1]["confidence"] = _clamp01(_safe_float(actions[-1].get("confidence", 0.5), 0.5) * 0.3)
                actions[-1]["risk_level"] = "high"

    if not actions:
        actions.append(
            {
                "action_id": "act_noop_fallback",
                "node_id": "none",
                "node_text": "",
                "type": "noop",
                "action_intent": "unknown",
                "action_target": goal_info.get("target", ""),
                "intent_confidence": 0.0,
                "semantic_similarity_goal": 0.0,
                "params": {},
                "pre_conditions": [],
                "post_expectations": [],
                "cost_estimate": 0.0,
                "risk_level": "low",
                "confidence": 0.5,
            }
        )
    return actions


def estimate_metrics_v01(
    nodes: List[Dict[str, Any]],
    relations: List[Dict[str, Any]],
    actions: List[Dict[str, Any]],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    node_conf_mean = 0.0
    if nodes:
        node_conf_mean = sum(_safe_float(n.get("confidence", 0.0), 0.0) for n in nodes) / len(nodes)
    actionability_ratio = 0.0
    if actions:
        actionability_ratio = sum(_safe_float(a.get("confidence", 0.0), 0.0) for a in actions) / len(actions)

    coverage_raw = _safe_float(state.get("coverage"), -1.0)
    if coverage_raw < 0.0:
        physics = _ensure_dict(state.get("physics"))
        coverage_raw = _safe_float(physics.get("coverage"), -1.0)
    if coverage_raw < 0.0:
        # coverage が無い場合の近似。小さいほど安定とみなす前提。
        coverage_raw = max(0.0, 1.5 - (0.7 * actionability_ratio) + (0.3 * (1.0 - node_conf_mean)))

    drift = _safe_float(state.get("drift"), -1.0)
    if drift < 0.0:
        drift = max(0.0, 1.0 - node_conf_mean)

    band_ratio = _safe_float(state.get("band_ratio"), -1.0)
    if band_ratio < 0.0:
        band_ratio = _clamp01(actionability_ratio * node_conf_mean)

    return {
        "drift": round(drift, 6),
        "coverage": round(max(0.0, coverage_raw), 6),
        "band_ratio": round(_clamp01(band_ratio), 6),
        "node_confidence_mean": round(_clamp01(node_conf_mean), 6),
        "actionability_ratio": round(_clamp01(actionability_ratio), 6),
        "relation_density": round(len(relations) / max(1, len(nodes)), 6),
    }


def build_ui_map_from_state_v01(
    state: Dict[str, Any],
    *,
    goal: Optional[str] = None,
    snap_id: Optional[str] = None,
    strict: bool = False,
) -> Dict[str, Any]:
    safe_state = _ensure_dict(state)
    page = _ensure_dict(safe_state.get("page"))
    url = str(
        safe_state.get("url")
        or page.get("url")
        or _ensure_dict(safe_state.get("ui")).get("url")
        or "about:blank"
    ).strip()
    title = str(
        safe_state.get("title")
        or page.get("title")
        or _ensure_dict(safe_state.get("ui")).get("title")
        or ""
    ).strip()

    resolved_goal = goal or str(safe_state.get("goal", "")).strip()
    nodes = _extract_nodes(safe_state, goal=resolved_goal)
    relations = infer_relations_v01(nodes)
    actions = infer_actions_v01(nodes, goal=resolved_goal)
    metrics = estimate_metrics_v01(nodes, relations, actions, safe_state)

    sid = (snap_id or str(safe_state.get("snap_id", "")).strip()) or f"snap_{state_digest_v01(safe_state)[:12]}"
    payload: Dict[str, Any] = {
        "version": "ui_map_v01",
        "snap_id": sid,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "page": {
            "url": url or "about:blank",
            "title": title,
            "viewport": _ensure_dict(page.get("viewport")),
            "context": _ensure_dict(page.get("context")),
        },
        "nodes": nodes,
        "relations": relations,
        "actions": actions,
        "hints": [
            {"key": "goal", "value": resolved_goal, "priority": 90}
            if resolved_goal
            else {"key": "goal", "value": "unspecified", "priority": 10}
        ],
        "metrics": metrics,
        "digests": {},
        "log_hook": {
            "origin_snap_id": str(safe_state.get("origin_snap_id", "")).strip(),
            "update_policy": "append",
            "update_reason": "state_to_ui_map_v01",
            "error_flag": False,
            "error_message": "",
        },
    }

    validation = validate_ui_map_v01(payload)
    normalized = validation.normalized
    if validation.errors:
        normalized["log_hook"] = {
            **_ensure_dict(normalized.get("log_hook")),
            "error_flag": True,
            "error_message": "; ".join(validation.errors),
            "update_reason": "state_to_ui_map_v01_with_warnings",
        }
        if strict:
            raise ValueError(f"ui_map_v01 validation failed: {validation.errors}")
    return normalized
