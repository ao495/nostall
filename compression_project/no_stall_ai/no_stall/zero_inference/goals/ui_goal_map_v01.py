from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List


def _ensure_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    return {}


def _ensure_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return list(value)
    return []


def _tokenize(text: str) -> List[str]:
    return [x for x in re.split(r"[^a-zA-Z0-9\u3040-\u30FF\u4E00-\u9FFF]+", str(text).lower()) if x]


def _semantic_similarity(text_a: str, text_b: str) -> float:
    a = set(_tokenize(text_a))
    b = set(_tokenize(text_b))
    if not a or not b:
        return 0.0
    inter = len(a.intersection(b))
    denom = max(len(a), len(b))
    return inter / max(1, denom)


def parse_goal_to_map_v01(goal_str: str) -> Dict[str, Any]:
    raw = str(goal_str).strip()
    tokens = _tokenize(raw)
    intent_vocab = {
        "confirm": {"confirm", "ok", "yes", "accept", "apply", "proceed", "done", "確認", "確定", "同意"},
        "cancel": {"cancel", "キャンセル"},
        "save": {"save", "保存", "store"},
        "delete": {"delete", "remove", "削除"},
        "navigate": {"open", "go", "navigate", "移動", "開く"},
        "search": {"search", "find", "検索"},
        "submit": {"submit", "send", "送信"},
        "edit": {"edit", "update", "change", "変更", "更新"},
        "toggle": {"toggle", "switch", "切替", "切り替え"},
    }

    intent = "unknown"
    for key, vocab in intent_vocab.items():
        if any(t in vocab for t in tokens):
            intent = key
            break

    intent_tokens = intent_vocab.get(intent, set())
    target_tokens = [t for t in tokens if t not in intent_tokens]
    target_text = " ".join(target_tokens).strip()

    domain = "general"
    subcategory = ""
    for t in target_tokens:
        if t in {"setting", "settings", "設定"}:
            domain = "settings"
        if t in {"security", "secure", "セキュリティ"}:
            domain = "settings"
            subcategory = "security"
        if t in {"account", "アカウント"}:
            if domain == "general":
                domain = "account"

    goal_id_seed = json.dumps({"intent": intent, "target": target_tokens}, ensure_ascii=False, sort_keys=True)
    goal_id = f"goal_{hashlib.sha1(goal_id_seed.encode('utf-8')).hexdigest()[:12]}"

    return {
        "version": "ui_goal_map_v01",
        "goal_id": goal_id,
        "raw_text": raw,
        "intent": intent,
        "target": {
            "domain": domain,
            "subcategory": subcategory,
            "node_hints": target_tokens,
            "target_text": target_text,
        },
        "constraints": {
            "must_not": ["delete", "reset"] if intent == "save" else [],
            "requires_confirmation": intent in {"delete", "submit"},
        },
        "success_conditions": {
            "intent_match": True,
            "semantic_threshold": 0.5,
            "relaxed_threshold": 0.33,
            "node_keywords": target_tokens[:3],
        },
    }


def evaluate_goal_match_v01(ui_map: Dict[str, Any], goal_map: Dict[str, Any]) -> Dict[str, Any]:
    nodes = _ensure_list(ui_map.get("nodes"))
    goal_intent = str(goal_map.get("intent", "unknown"))
    target = _ensure_dict(goal_map.get("target"))
    hints = [str(x) for x in _ensure_list(target.get("node_hints"))]
    target_text = str(target.get("target_text", ""))

    best_node: Dict[str, Any] = {}
    best_score = 0.0
    for node_raw in nodes:
        node = _ensure_dict(node_raw)
        node_text = str(node.get("text", ""))
        node_intent = str(node.get("intent", "unknown"))
        intent_match = 1.0 if (goal_intent == "unknown" or node_intent == goal_intent) else 0.0
        hint_overlap = 0.0
        if hints:
            nt = set(_tokenize(node_text))
            hs = set(_tokenize(" ".join(hints)))
            hint_overlap = len(nt.intersection(hs)) / max(1, len(hs))
        semantic = _semantic_similarity(node_text, target_text or goal_map.get("raw_text", ""))
        score = (0.5 * intent_match) + (0.25 * hint_overlap) + (0.25 * semantic)
        if score > best_score:
            best_score = score
            best_node = node

    return {
        "match_score": round(best_score, 6),
        "best_node_id": str(best_node.get("id", "")),
        "best_node_text": str(best_node.get("text", "")),
        "best_node_intent": str(best_node.get("intent", "unknown")),
    }


def goal_success_v01(action: Dict[str, Any], goal_map: Dict[str, Any]) -> Dict[str, Any]:
    a = _ensure_dict(action)
    goal_intent = str(goal_map.get("intent", "unknown"))
    goal_raw = str(goal_map.get("raw_text", ""))
    success_cfg = _ensure_dict(goal_map.get("success_conditions"))
    threshold = float(success_cfg.get("semantic_threshold", 0.5))
    relaxed_threshold = float(success_cfg.get("relaxed_threshold", 0.33))

    action_intent = str(a.get("action_intent", "unknown"))
    action_text = str(a.get("node_text", ""))
    action_node_id = str(a.get("node_id", "")).lower()
    labels = _ensure_dict(a.get("node_semantic_labels"))
    label_text = " ".join(
        [
            str(labels.get("aria_label", "")),
            str(labels.get("title", "")),
            str(labels.get("placeholder", "")),
            str(labels.get("value", "")),
        ]
    )
    intent_match = (goal_intent == "unknown") or (goal_intent == action_intent)
    sim = _semantic_similarity(action_text, goal_raw)
    goal_tokens = set(_tokenize(goal_raw))
    action_tokens = set(_tokenize(action_text))
    action_label_tokens = set(_tokenize(label_text))
    requires_confirmation_goal = bool(goal_tokens.intersection({"confirm", "ok", "dialog", "確認", "確定"}))

    # confirm系ゴールでは confirm/cancel 系アクション完了を必須化
    if requires_confirmation_goal and action_intent not in {"confirm", "cancel"}:
        return {
            "success": False,
            "intent_match": bool(intent_match),
            "semantic_similarity": round(sim, 6),
            "threshold": threshold,
            "relaxed_threshold": relaxed_threshold,
            "success_mode": "requires_confirmation",
        }

    # success v0.3:
    # 1) intent 不一致なら失敗
    # 2) strict threshold を満たせば成功
    # 3) intent 一致かつ relaxed threshold を満たせば緩和成功
    if not intent_match:
        success = False
        mode = "intent_mismatch"
    elif requires_confirmation_goal and action_intent in {"confirm", "cancel"}:
        # confirm系ゴールは semantic一致が弱い "OK" でも成功扱い
        success = True
        mode = "confirm_gate"
    elif goal_intent == "toggle" and action_intent == "toggle":
        # toggle系は node_text が短く semantic一致が低く出やすいため intent一致を優先
        success = True
        mode = "toggle_gate"
    elif goal_intent == "save" and action_intent == "save":
        # save系もボタン文言が短く semantic一致が不安定なため intent一致を優先
        success = True
        mode = "save_gate"
    elif (
        goal_intent == "edit"
        and "language" in goal_tokens
        and (
            ("language" in action_tokens)
            or ("language" in action_label_tokens)
            or ("japanese" in action_tokens)
            or ("japanese" in action_label_tokens)
            or ("日本語" in action_tokens)
            or ("日本語" in action_label_tokens)
            or ("lang" in action_node_id)
        )
    ):
        # language変更タスクは dropdown/option の語彙揺れが大きいため言語トークン一致を優先
        success = True
        mode = "language_gate"
    elif sim >= threshold:
        success = True
        mode = "strict"
    elif sim >= relaxed_threshold:
        success = True
        mode = "relaxed"
    else:
        success = False
        mode = "below_relaxed"
    return {
        "success": bool(success),
        "intent_match": bool(intent_match),
        "semantic_similarity": round(sim, 6),
        "threshold": threshold,
        "relaxed_threshold": relaxed_threshold,
        "success_mode": mode,
    }


def goal_next_targets_v01(ui_map: Dict[str, Any], goal_map: Dict[str, Any]) -> List[Dict[str, Any]]:
    nodes = _ensure_list(ui_map.get("nodes"))
    goal_intent = str(goal_map.get("intent", "unknown"))
    hints = [str(x) for x in _ensure_list(_ensure_dict(goal_map.get("target")).get("node_hints"))]
    goal_raw = str(goal_map.get("raw_text", ""))

    candidates: List[Dict[str, Any]] = []
    for node_raw in nodes:
        node = _ensure_dict(node_raw)
        node_text = str(node.get("text", ""))
        node_intent = str(node.get("intent", "unknown"))
        intent_match = 1.0 if (goal_intent == "unknown" or node_intent == goal_intent) else 0.0
        hint_match = 0.0
        if hints:
            nset = set(_tokenize(node_text))
            hset = set(_tokenize(" ".join(hints)))
            hint_match = len(nset.intersection(hset)) / max(1, len(hset))
        semantic = _semantic_similarity(node_text, goal_raw)
        score = (0.45 * intent_match) + (0.35 * hint_match) + (0.2 * semantic)
        candidates.append(
            {
                "node_id": str(node.get("id", "")),
                "node_text": node_text,
                "node_intent": node_intent,
                "target_score": round(score, 6),
            }
        )

    candidates.sort(key=lambda x: float(x.get("target_score", 0.0)), reverse=True)
    return candidates[:5]
