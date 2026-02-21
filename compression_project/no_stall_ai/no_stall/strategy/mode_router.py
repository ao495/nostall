from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional


CAUSE_TO_MODE = {
    "law_reject": "research_opt",
    "sigma_drop": "robust_opt",
    "cost_spike": "structure_opt",
    "mini_bias": "creative_opt",
    "structure_mismatch": "research_opt",
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _iter_metric_files(metrics_log_dir: Path) -> List[Path]:
    if not metrics_log_dir.exists():
        return []
    files = sorted(metrics_log_dir.glob("structure_metrics_*.jsonl"))
    return files


def _load_recent_rows(metrics_log_dir: Path, max_rows: int = 200) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    files = _iter_metric_files(metrics_log_dir)
    for path in reversed(files):
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            text = line.strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
            if len(rows) >= max_rows:
                return rows
    return rows


def _cause_score(row: Mapping[str, Any], cause: str) -> float:
    if cause == "law_reject":
        return _safe_float(row.get("failure_law_reject_count"), 0.0)
    if cause == "sigma_drop":
        return _safe_float(row.get("failure_sigma_drop_avg"), 0.0)
    if cause == "cost_spike":
        return _safe_float(row.get("failure_cost_spike_avg"), 0.0)
    if cause == "mini_bias":
        return _safe_float(row.get("failure_mini_bias_ratio"), 0.0)
    if cause == "structure_mismatch":
        return _safe_float(row.get("failure_structure_mismatch_count"), 0.0)
    return 0.0


def _dominant_cause_from_rows(rows: List[Mapping[str, Any]], window: int = 20) -> Dict[str, Any]:
    considered = rows[: max(window, 1)]
    if not considered:
        return {
            "dominant_cause": "none",
            "confidence": 0.0,
            "history": [],
            "scores": {},
        }

    weighted: Dict[str, float] = {k: 0.0 for k in CAUSE_TO_MODE.keys()}
    history: List[Dict[str, Any]] = []
    for row in considered:
        success = row.get("success")
        dominant = str(row.get("failure_dominant_cause") or "none")
        history.append(
            {
                "timestamp": row.get("timestamp"),
                "dominant_cause": dominant,
                "success": success,
            }
        )
        # Failures are weighted higher than successful rows.
        fail_boost = 2.0 if success is False else 1.0
        for cause in weighted.keys():
            weighted[cause] += _cause_score(row, cause) * fail_boost

    top_cause, top_score = max(weighted.items(), key=lambda kv: kv[1])
    total = sum(weighted.values())
    confidence = (top_score / total) if total > 1e-12 else 0.0
    if top_score <= 0:
        top_cause = "none"

    return {
        "dominant_cause": top_cause,
        "confidence": confidence,
        "history": history,
        "scores": weighted,
    }


def _map_cause_to_mode(dominant_cause: str, default_mode: str) -> str:
    mapped = CAUSE_TO_MODE.get(dominant_cause)
    if not mapped:
        return default_mode
    return mapped


def select_structure_strategy_mode(
    default_mode: str,
    metrics_log_dir: str | Path = "nostall_os/parallel_logs",
    window: int = 20,
    min_confidence: float = 0.2,
) -> Dict[str, Any]:
    base_mode = str(default_mode or "structure_opt")
    rows = _load_recent_rows(Path(metrics_log_dir))
    snapshot = _dominant_cause_from_rows(rows, window=window)
    dominant = str(snapshot.get("dominant_cause") or "none")
    confidence = _safe_float(snapshot.get("confidence"), 0.0)

    selected = base_mode
    reason = "default_mode"
    if dominant != "none" and confidence >= min_confidence:
        selected = _map_cause_to_mode(dominant, base_mode)
        reason = "dominant_failure_cause"

    return {
        "selected_mode": selected,
        "default_mode": base_mode,
        "dominant_cause": dominant,
        "confidence": confidence,
        "reason": reason,
        "history": snapshot.get("history", []),
        "scores": snapshot.get("scores", {}),
        "window": window,
    }
