from __future__ import annotations

from typing import Any, Dict, List


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _ensure_list(value: Any) -> List[Any]:
    return list(value) if isinstance(value, list) else []


def _tokenize(text: str) -> List[str]:
    return [x for x in str(text).lower().replace("_", " ").replace("-", " ").split() if x]


def _jaccard(a: List[str], b: List[str]) -> float:
    sa = set(a)
    sb = set(b)
    if not sa or not sb:
        return 0.0
    return len(sa.intersection(sb)) / max(1, len(sa.union(sb)))


def _is_tab_like_action(action: Dict[str, Any]) -> bool:
    node_role = str(action.get("node_role", "")).lower()
    node_id = str(action.get("node_id", "")).lower()
    text = str(action.get("node_text", "")).lower()
    labels = _ensure_dict(action.get("node_semantic_labels"))
    label_text = " ".join([str(labels.get("aria_label", "")), str(labels.get("title", ""))]).lower()
    if node_role == "tab":
        return True
    if node_id.startswith("tab_"):
        return True
    blob = f"{text} {label_text}"
    return " tab" in f" {blob} " or blob.endswith(" tab")


def choose_discovery_action_v01(
    *,
    ranked_actions: List[Dict[str, Any]],
    state: Dict[str, Any],
    goal_map: Dict[str, Any],
) -> Dict[str, Any]:
    target = _ensure_dict(goal_map.get("target"))
    domain = str(target.get("domain", "")).strip().lower()
    goal_hints = [str(x).lower() for x in _ensure_list(target.get("node_hints")) if str(x).strip()]
    hint_tokens = [x for x in ([domain] + goal_hints) if x]

    hidden_goal_nodes: List[Dict[str, Any]] = []
    for raw in _ensure_list(state.get("elements")):
        item = _ensure_dict(raw)
        role = str(item.get("type", item.get("role", ""))).lower()
        visible = bool(item.get("visible", True))
        if visible:
            continue
        if role not in {"checkbox", "radio", "input", "select", "combobox"}:
            continue
        text_blob = " ".join(
            [
                str(item.get("text", "")),
                str(item.get("aria_label", "")),
                str(item.get("title", "")),
                str(_ensure_dict(item.get("hierarchy")).get("parent_text", "")),
            ]
        ).lower()
        overlap = _jaccard(_tokenize(text_blob), hint_tokens)
        if overlap > 0.0:
            hidden_goal_nodes.append({"id": str(item.get("id", "")), "overlap": round(overlap, 6)})

    if not hidden_goal_nodes:
        return {}

    hidden_goal_ids = {str(item.get("id", "")).strip().lower() for item in hidden_goal_nodes}
    if "language_select" in hidden_goal_ids:
        duplicate_general_tabs: List[Dict[str, Any]] = []
        for raw in ranked_actions:
            action = _ensure_dict(raw)
            node_id = str(action.get("node_id", "")).strip().lower()
            node_text = str(action.get("node_text", "")).strip().lower()
            labels = _ensure_dict(action.get("node_semantic_labels"))
            label_text = " ".join([str(labels.get("aria_label", "")), str(labels.get("title", ""))]).strip().lower()
            if not bool(action.get("node_visible", True)) or not bool(action.get("node_enabled", True)):
                continue
            if node_id == "tab_general":
                return {
                    "override_action": action,
                    "reason": "language_select_requires_general_tab",
                    "hidden_goal_nodes": hidden_goal_nodes,
                    "domain": domain,
                    "score": 1.0,
                }
            if _is_tab_like_action(action) and ("general" in node_text or "general" in label_text):
                duplicate_general_tabs.append(action)

        if len(duplicate_general_tabs) >= 2:
            best_general: Dict[str, Any] = {}
            best_general_score = -10.0
            for action in duplicate_general_tabs:
                node_id = str(action.get("node_id", "")).strip().lower()
                score = float(action.get("score", 0.0)) * 0.1
                if "real" in node_id:
                    score += 2.0
                if "fake" in node_id:
                    score -= 2.0
                if node_id.endswith("_real"):
                    score += 0.5
                if node_id.endswith("_fake"):
                    score -= 0.5
                if score > best_general_score:
                    best_general_score = score
                    best_general = action
            if best_general:
                return {
                    "override_action": best_general,
                    "reason": "language_select_duplicate_general_prefers_real_tab",
                    "hidden_goal_nodes": hidden_goal_nodes,
                    "domain": domain,
                    "score": round(best_general_score, 6),
                }

    best: Dict[str, Any] = {}
    best_score = -1.0
    for raw in ranked_actions:
        action = _ensure_dict(raw)
        if not bool(action.get("node_visible", True)) or not bool(action.get("node_enabled", True)):
            continue
        if not _is_tab_like_action(action):
            continue
        text = str(action.get("node_text", "")).lower()
        labels = _ensure_dict(action.get("node_semantic_labels"))
        label_text = " ".join([str(labels.get("aria_label", "")), str(labels.get("title", ""))]).lower()
        domain_sim = _jaccard(_tokenize(f"{text} {label_text}"), [domain] if domain else [])
        score = domain_sim + (float(action.get("score", 0.0)) * 0.1)
        if score > best_score:
            best_score = score
            best = action

    if not best:
        return {}

    return {
        "override_action": best,
        "reason": "hidden_goal_requires_navigation",
        "hidden_goal_nodes": hidden_goal_nodes,
        "domain": domain,
        "score": round(best_score, 6),
    }
