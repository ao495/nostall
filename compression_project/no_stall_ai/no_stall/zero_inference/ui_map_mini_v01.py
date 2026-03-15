from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _ensure_dict(v: Any) -> Dict[str, Any]:
    return dict(v) if isinstance(v, dict) else {}


def _ensure_list(v: Any) -> List[Any]:
    return list(v) if isinstance(v, list) else []


def _f(v: Any, d: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return d


def _tokenize(text: str) -> List[str]:
    return [x for x in re.split(r"[^a-zA-Z0-9\u3040-\u30FF\u4E00-\u9FFF]+", str(text).lower()) if x]


def _jaccard(a: List[str], b: List[str]) -> float:
    sa = set(a)
    sb = set(b)
    if not sa or not sb:
        return 0.0
    return len(sa.intersection(sb)) / max(1, len(sa.union(sb)))


def _goal_intent(goal: str) -> str:
    g = str(goal).lower()
    if any(x in g for x in ("save", "保存", "apply", "適用", "confirm", "ok", "yes", "accept", "確認")):
        return "confirm"
    if any(x in g for x in ("search", "検索")):
        return "search"
    if any(x in g for x in ("edit", "change", "update", "変更", "更新")):
        return "edit"
    return "unknown"


def extract_ui_map_mini_structure_features_v03(ui_map: Dict[str, Any], goal: str = "") -> Dict[str, Any]:
    nodes = _ensure_list(ui_map.get("nodes"))
    actions = _ensure_list(ui_map.get("actions"))
    goal_tokens = set(_tokenize(goal))
    goal_intent = _goal_intent(goal)

    modal_depth = 0
    tab_count = 0
    active_tab = ""
    actionable_count = 0
    visible_target_count = 0
    delayed_load_flag = False

    for raw in nodes:
        node = _ensure_dict(raw)
        role = str(node.get("role", "")).lower()
        text = str(node.get("text", "")).lower()
        state = _ensure_dict(node.get("state"))
        visible = bool(state.get("visible", True))
        disabled = bool(state.get("disabled", False))
        loading = bool(state.get("loading", False))
        semantic_labels = _ensure_dict(node.get("semantic_labels"))
        attrs = _ensure_dict(node.get("attrs"))
        hierarchy = _ensure_dict(node.get("hierarchy"))

        if role == "modal":
            modal_depth = max(modal_depth, int(_f(hierarchy.get("depth", 1), 1)))

        if role == "tab":
            tab_count += 1
            if bool(state.get("active", False)) and text:
                active_tab = text

        if role in {"button", "link", "input", "checkbox", "radio", "select", "tab"}:
            actionable_count += 1

        text_tokens = set(_tokenize(text))
        intent = str(node.get("intent", "")).lower()
        if visible and not disabled and role in {"button", "link", "input", "checkbox", "radio", "select", "tab"}:
            target_match = False
            if goal_tokens and text_tokens.intersection(goal_tokens):
                target_match = True
            if goal_intent != "unknown" and intent == goal_intent:
                target_match = True
            if target_match:
                visible_target_count += 1

        if loading:
            delayed_load_flag = True
        if (not visible) and role in {"button", "input", "select", "tab", "link"}:
            delayed_load_flag = True
        if str(semantic_labels.get("aria_hidden", "")).lower() == "true":
            delayed_load_flag = True
        if str(attrs.get("source_type", "")).lower() in {"hidden", "skeleton"}:
            delayed_load_flag = True

    if not active_tab:
        for raw in actions:
            action = _ensure_dict(raw)
            if str(action.get("type", "")).lower() == "navigate" and str(action.get("node_id", "")):
                break

    return {
        "modal_depth": int(modal_depth),
        "actionable_count": int(actionable_count),
        "visible_target_count": int(visible_target_count),
        "tab_count": int(tab_count),
        "active_tab": str(active_tab),
        "delayed_load_flag": bool(delayed_load_flag),
    }


def _append_jsonl(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def _build_index_row(ui_map: Dict[str, Any], goal: str, map_json_path: Path) -> Dict[str, Any]:
    page = _ensure_dict(ui_map.get("page"))
    metrics = _ensure_dict(ui_map.get("metrics"))
    digests = _ensure_dict(ui_map.get("digests"))
    nodes = _ensure_list(ui_map.get("nodes"))
    actions = _ensure_list(ui_map.get("actions"))
    role_set = sorted({str(_ensure_dict(n).get("role", "unknown")) for n in nodes if isinstance(n, dict)})
    intent_set = sorted({str(_ensure_dict(a).get("action_intent", "unknown")) for a in actions if isinstance(a, dict)})
    text_tokens: List[str] = []
    for n in nodes[:400]:
        d = _ensure_dict(n)
        text_tokens.extend(_tokenize(str(d.get("text", ""))))
    structure = extract_ui_map_mini_structure_features_v03(ui_map, goal=goal)
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "snap_id": str(ui_map.get("snap_id", "")),
        "url": str(page.get("url", "")),
        "title": str(page.get("title", "")),
        "goal": str(goal or ""),
        "goal_tokens": sorted(set(_tokenize(goal))),
        "text_tokens_sample": sorted(set(text_tokens))[:120],
        "node_count": len(nodes),
        "action_count": len(actions),
        "roles": role_set,
        "action_intents": intent_set,
        "coverage": _f(metrics.get("coverage", 0.0), 0.0),
        "drift": _f(metrics.get("drift", 0.0), 0.0),
        "semantic_digest": str(digests.get("semantic_digest", "")),
        "action_digest": str(digests.get("action_digest", "")),
        "state_digest": str(digests.get("state_digest", "")),
        "structure_features": structure,
        "map_json_path": str(map_json_path),
    }


def append_ui_map_mini_v01(ui_map: Dict[str, Any], goal: str, out_dir: Path | str) -> Dict[str, Any]:
    base = Path(out_dir)
    maps_dir = base / "maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    index_path = base / "ui_map_mini_index_v01.jsonl"

    snap_id = str(ui_map.get("snap_id", "")).strip() or f"snap_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    map_path = maps_dir / f"{snap_id}.json"
    map_path.write_text(json.dumps(ui_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    row = _build_index_row(ui_map, goal=goal, map_json_path=map_path)
    _append_jsonl(index_path, row)
    return {
        "saved": True,
        "index_path": str(index_path),
        "map_json_path": str(map_path),
        "row": row,
    }


def query_ui_map_mini_v01(
    *,
    out_dir: Path | str,
    goal: str,
    current_ui_map: Optional[Dict[str, Any]] = None,
    top_k: int = 5,
) -> Dict[str, Any]:
    base = Path(out_dir)
    index_path = base / "ui_map_mini_index_v01.jsonl"
    rows = _load_jsonl(index_path)
    if not rows:
        return {"index_path": str(index_path), "matches": []}

    goal_tokens = _tokenize(goal)
    current_digests = _ensure_dict(_ensure_dict(current_ui_map).get("digests"))
    current_roles = sorted(
        {
            str(_ensure_dict(n).get("role", "unknown"))
            for n in _ensure_list(_ensure_dict(current_ui_map).get("nodes"))
            if isinstance(n, dict)
        }
    )

    ranked: List[Dict[str, Any]] = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        score = 0.0
        goal_sim = _jaccard(goal_tokens, _ensure_list(r.get("goal_tokens")))
        score += 0.55 * goal_sim
        role_sim = _jaccard(current_roles, [str(x) for x in _ensure_list(r.get("roles"))])
        score += 0.20 * role_sim
        if current_digests and str(r.get("semantic_digest", "")) == str(current_digests.get("semantic_digest", "")):
            score += 0.15
        if current_digests and str(r.get("action_digest", "")) == str(current_digests.get("action_digest", "")):
            score += 0.10
        ranked.append(
            {
                "score": round(score, 6),
                "goal_similarity": round(goal_sim, 6),
                "role_similarity": round(role_sim, 6),
                "row": r,
            }
        )

    ranked.sort(key=lambda x: float(x.get("score", 0.0)), reverse=True)
    return {
        "index_path": str(index_path),
        "matches": ranked[: max(1, int(top_k))],
    }
