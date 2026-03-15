from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCHEMA_PATH = Path(__file__).resolve().parents[1] / "config" / "ui_map_schema_v01.json"


@dataclass
class UIMapValidationResult:
    valid: bool
    errors: List[str]
    normalized: Dict[str, Any]


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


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


def _normalize_node(node: Dict[str, Any]) -> Dict[str, Any]:
    state = _ensure_dict(node.get("state"))
    return {
        **node,
        "id": str(node.get("id", "")).strip(),
        "role": str(node.get("role", "unknown")).strip() or "unknown",
        "intent": str(node.get("intent", "unknown")).strip() or "unknown",
        "text": str(node.get("text", "")),
        "state": {
            "active": bool(state.get("active", False)),
            "disabled": bool(state.get("disabled", False)),
            "loading": bool(state.get("loading", False)),
            "visible": bool(state.get("visible", True)),
            **state,
        },
        "semantic_group": str(node.get("semantic_group", "")).strip(),
        "affordance_score": _clamp01(_safe_float(node.get("affordance_score", 0.0), 0.0)),
        "confidence": _clamp01(_safe_float(node.get("confidence", 0.0), 0.0)),
    }


def _normalize_action(action: Dict[str, Any]) -> Dict[str, Any]:
    return {
        **action,
        "action_id": str(action.get("action_id", "")).strip(),
        "node_id": str(action.get("node_id", "")).strip(),
        "type": str(action.get("type", "noop")).strip() or "noop",
        "pre_conditions": [str(x) for x in _ensure_list(action.get("pre_conditions"))],
        "post_expectations": [str(x) for x in _ensure_list(action.get("post_expectations"))],
        "cost_estimate": max(0.0, _safe_float(action.get("cost_estimate", 0.0), 0.0)),
        "risk_level": str(action.get("risk_level", "low")).strip() or "low",
        "confidence": _clamp01(_safe_float(action.get("confidence", 0.0), 0.0)),
    }


def build_ui_map_digests(ui_map: Dict[str, Any]) -> Dict[str, str]:
    nodes = _ensure_list(ui_map.get("nodes"))
    actions = _ensure_list(ui_map.get("actions"))
    page = _ensure_dict(ui_map.get("page"))
    metrics = _ensure_dict(ui_map.get("metrics"))

    semantic_payload = {
        "url": page.get("url", ""),
        "title": page.get("title", ""),
        "nodes": [
            {
                "id": str(n.get("id", "")),
                "role": str(n.get("role", "")),
                "intent": str(n.get("intent", "")),
                "group": str(n.get("semantic_group", "")),
            }
            for n in nodes
        ],
    }
    action_payload = {
        "actions": [
            {
                "action_id": str(a.get("action_id", "")),
                "node_id": str(a.get("node_id", "")),
                "type": str(a.get("type", "")),
                "risk_level": str(a.get("risk_level", "")),
            }
            for a in actions
        ]
    }
    state_payload = {
        "metrics": {
            "coverage": _safe_float(metrics.get("coverage", 0.0), 0.0),
            "band_ratio": _clamp01(_safe_float(metrics.get("band_ratio", 0.0), 0.0)),
            "drift": _safe_float(metrics.get("drift", 0.0), 0.0),
        },
        "node_state": [
            {
                "id": str(n.get("id", "")),
                "active": bool(_ensure_dict(n.get("state")).get("active", False)),
                "disabled": bool(_ensure_dict(n.get("state")).get("disabled", False)),
                "loading": bool(_ensure_dict(n.get("state")).get("loading", False)),
            }
            for n in nodes
        ],
    }

    return {
        "semantic_digest": _sha256_text(json.dumps(semantic_payload, ensure_ascii=False, sort_keys=True)),
        "action_digest": _sha256_text(json.dumps(action_payload, ensure_ascii=False, sort_keys=True)),
        "state_digest": _sha256_text(json.dumps(state_payload, ensure_ascii=False, sort_keys=True)),
    }


def normalize_ui_map_v01(payload: Dict[str, Any]) -> Dict[str, Any]:
    page = _ensure_dict(payload.get("page"))
    nodes = [_normalize_node(_ensure_dict(node)) for node in _ensure_list(payload.get("nodes"))]
    actions = [_normalize_action(_ensure_dict(a)) for a in _ensure_list(payload.get("actions"))]
    relations = [_ensure_dict(r) for r in _ensure_list(payload.get("relations"))]
    hints = [_ensure_dict(h) for h in _ensure_list(payload.get("hints"))]
    metrics = _ensure_dict(payload.get("metrics"))
    digests = _ensure_dict(payload.get("digests"))
    log_hook = _ensure_dict(payload.get("log_hook"))

    node_conf_mean = 0.0
    if nodes:
        node_conf_mean = sum(_safe_float(n.get("confidence", 0.0), 0.0) for n in nodes) / len(nodes)
    actionability_ratio = 0.0
    if actions:
        actionability_ratio = sum(_safe_float(a.get("confidence", 0.0), 0.0) for a in actions) / len(actions)

    normalized = {
        **payload,
        "version": "ui_map_v01",
        "snap_id": str(payload.get("snap_id", "")).strip(),
        "timestamp": str(payload.get("timestamp", "")).strip(),
        "page": {
            **page,
            "url": str(page.get("url", "")).strip(),
            "title": str(page.get("title", "")),
        },
        "nodes": nodes,
        "relations": relations,
        "actions": actions,
        "hints": hints,
        "metrics": {
            **metrics,
            "drift": _safe_float(metrics.get("drift", 0.0), 0.0),
            "coverage": max(0.0, _safe_float(metrics.get("coverage", 0.0), 0.0)),
            "band_ratio": _clamp01(_safe_float(metrics.get("band_ratio", 0.0), 0.0)),
            "node_confidence_mean": _clamp01(
                _safe_float(metrics.get("node_confidence_mean", node_conf_mean), node_conf_mean)
            ),
            "actionability_ratio": _clamp01(
                _safe_float(metrics.get("actionability_ratio", actionability_ratio), actionability_ratio)
            ),
        },
        "digests": digests,
        "log_hook": {
            "origin_snap_id": str(log_hook.get("origin_snap_id", "")).strip(),
            "update_policy": str(log_hook.get("update_policy", "append")).strip() or "append",
            "update_reason": str(log_hook.get("update_reason", "")).strip(),
            "error_flag": bool(log_hook.get("error_flag", False)),
            "error_message": str(log_hook.get("error_message", "")),
        },
    }

    # digest が不足している場合は補完
    digest_required = {"semantic_digest", "action_digest", "state_digest"}
    if not digest_required.issubset(set(_ensure_dict(normalized.get("digests")).keys())):
        normalized["digests"] = build_ui_map_digests(normalized)

    return normalized


def _basic_validate(normalized: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    if normalized.get("version") != "ui_map_v01":
        errors.append("version must be 'ui_map_v01'")
    if not str(normalized.get("snap_id", "")).strip():
        errors.append("snap_id is required")

    page = _ensure_dict(normalized.get("page"))
    if not str(page.get("url", "")).strip():
        errors.append("page.url is required")

    nodes = _ensure_list(normalized.get("nodes"))
    actions = _ensure_list(normalized.get("actions"))
    metrics = _ensure_dict(normalized.get("metrics"))

    if not isinstance(nodes, list):
        errors.append("nodes must be list")
    if not isinstance(actions, list):
        errors.append("actions must be list")
    if "coverage" not in metrics:
        errors.append("metrics.coverage is required")

    node_ids = {str(_ensure_dict(n).get("id", "")).strip() for n in nodes}
    node_ids.discard("")
    for action in actions:
        action_dict = _ensure_dict(action)
        node_id = str(action_dict.get("node_id", "")).strip()
        if not node_id:
            errors.append("actions[].node_id is required")
        elif node_id not in node_ids:
            errors.append(f"actions[].node_id references unknown node: {node_id}")
    return errors


def _jsonschema_validate(normalized: Dict[str, Any]) -> Tuple[bool, List[str]]:
    try:
        import jsonschema  # type: ignore
    except Exception:
        return True, []

    try:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, [f"failed to load schema: {exc}"]

    validator = jsonschema.Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(normalized), key=lambda e: list(e.path))
    if not errors:
        return True, []

    messages = []
    for err in errors:
        path = ".".join(str(x) for x in err.path) if err.path else "$"
        messages.append(f"{path}: {err.message}")
    return False, messages


def validate_ui_map_v01(payload: Dict[str, Any]) -> UIMapValidationResult:
    normalized = normalize_ui_map_v01(payload)
    errors = _basic_validate(normalized)

    schema_ok, schema_errors = _jsonschema_validate(normalized)
    if not schema_ok:
        errors.extend(schema_errors)

    return UIMapValidationResult(valid=(len(errors) == 0), errors=errors, normalized=normalized)


def load_ui_map_v01(path: Path | str) -> Dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("ui_map payload must be an object")
    return payload


def save_ui_map_v01(path: Path | str, payload: Dict[str, Any]) -> None:
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

