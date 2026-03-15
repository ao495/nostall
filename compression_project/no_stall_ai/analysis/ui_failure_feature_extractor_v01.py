from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .ui_failure_compare_v01 import _iter_input_files, _summarize_trace


def _json_dict(raw: str | Dict[str, Any] | None) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def _json_list(raw: str | List[Any] | None) -> List[Any]:
    if isinstance(raw, list):
        return raw
    try:
        value = json.loads(raw or "[]")
        return value if isinstance(value, list) else []
    except Exception:
        return []


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def row_to_feature_vector(row: Dict[str, Any]) -> Dict[str, Any]:
    axis = _json_dict(row.get("failure_axis_signals"))
    timeline = _json_dict(row.get("timeline_event_counts"))
    delta = _json_dict(row.get("delta_dom_true_counts"))
    before_states = _json_list(row.get("planner_state_before_sequence"))
    after_states = _json_list(row.get("planner_state_after_sequence"))
    initial_missing = _json_list(row.get("missing_tracked_nodes_initial"))
    final_missing = _json_list(row.get("missing_tracked_nodes_final"))
    end_state = _json_dict(row.get("failure_end_state"))

    return {
        "scenario": str(row.get("scenario", "")),
        "status": str(row.get("status", "")),
        "last_success_mode": str(row.get("last_success_mode", "")),
        "step_count": _safe_int(row.get("step_count", 0), 0),
        "active_tab_final": str(row.get("active_tab_final", "")),
        "status_text_final": str(row.get("status_text_final", "")),
        "failure_phase": str(row.get("failure_phase", "unknown")),
        "ambiguity": bool(axis.get("ambiguity", False)),
        "identity_drift": bool(axis.get("identity_drift", False)),
        "delayed_subtree": bool(axis.get("delayed_subtree", False)),
        "semantic_wait_flag": bool(json.loads(row.get("semantic_wait_flag", "false")))
        if isinstance(row.get("semantic_wait_flag"), str)
        else bool(row.get("semantic_wait_flag", False)),
        "label_changed": _safe_int(delta.get("label_changed", 0), 0),
        "id_swapped": _safe_int(delta.get("id_swapped", 0), 0),
        "status_text_changed": _safe_int(delta.get("status_text_changed", 0), 0),
        "active_tab_changed": _safe_int(delta.get("active_tab_changed", 0), 0),
        "language_select_visible_changed": _safe_int(delta.get("language_select_visible_changed", 0), 0),
        "save_settings_enabled_changed": _safe_int(delta.get("save_settings_enabled_changed", 0), 0),
        "subtree_appeared": _safe_int(timeline.get("subtree_appeared", 0), 0),
        "generalized_subtree_wait": _safe_int(timeline.get("generalized_subtree_wait", 0), 0),
        "post_save_replan": _safe_int(timeline.get("post_save_replan", 0), 0),
        "candidate_resolution": _safe_int(timeline.get("candidate_resolution", 0), 0),
        "dom_capture_before": _safe_int(timeline.get("dom_capture_before", 0), 0),
        "missing_initial_count": len(initial_missing),
        "missing_final_count": len(final_missing),
        "initial_missing_nodes": initial_missing,
        "final_missing_nodes": final_missing,
        "planner_before": before_states,
        "planner_after": after_states,
        "final_visible_nodes": _json_list(end_state.get("final_visible_nodes")),
    }


def load_compare_rows(csv_path: str | Path) -> List[Dict[str, str]]:
    with Path(csv_path).open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_feature_vectors_from_compare(csv_path: str | Path) -> List[Dict[str, Any]]:
    return [row_to_feature_vector(row) for row in load_compare_rows(csv_path)]


def load_feature_vectors_from_traces(inputs: Iterable[str]) -> List[Dict[str, Any]]:
    vectors: List[Dict[str, Any]] = []
    for path in _iter_input_files(inputs):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(payload, dict) or "traces" not in payload or "plan_state" not in payload:
            continue
        vectors.append(row_to_feature_vector(_summarize_trace(payload, path)))
    return vectors
