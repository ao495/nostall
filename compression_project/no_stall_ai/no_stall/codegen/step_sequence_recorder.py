from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping
import json


DEFAULT_STATE_PATH = Path("nostall_os/state/step_sequence_state.json")
DEFAULT_LOG_DIR = Path("nostall_os/parallel_logs")
DEFAULT_WINDOW = 5
DEFAULT_PATTERN_K = 3
DEFAULT_MIN_TRIALS = 20


def _load_state(path: Path = DEFAULT_STATE_PATH) -> Dict[str, Any]:
    if not path.exists():
        return {"recent": [], "pattern_strategy_stats": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"recent": [], "pattern_strategy_stats": {}}
    if not isinstance(payload, dict):
        return {"recent": [], "pattern_strategy_stats": {}}
    payload.setdefault("recent", [])
    payload.setdefault("pattern_strategy_stats", {})
    return payload


def _save_state(state: Mapping[str, Any], path: Path = DEFAULT_STATE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _compact_event(event: Mapping[str, Any]) -> Dict[str, Any]:
    metrics = event.get("metrics") if isinstance(event.get("metrics"), Mapping) else {}
    return {
        "node": str(event.get("node") or ""),
        "failure_type": str(event.get("failure_type") or "unknown"),
        "router_cause": str(event.get("router_dominant_cause") or "unknown"),
        "patch_strategy": str(event.get("patch_strategy") or "none"),
        "success": bool(event.get("success")),
        "drift": float(metrics.get("drift_after") or 0.0),
    }


def _pattern_key(sequence: list[Mapping[str, Any]], k: int = DEFAULT_PATTERN_K) -> str:
    tail = sequence[-k:]
    fts = [str(x.get("failure_type") or "unknown") for x in tail]
    causes = [str(x.get("router_cause") or "unknown") for x in tail]
    return f"ft:{'>' .join(fts)}|cause:{'>' .join(causes)}"


def record_step_sequence_event(
    event: Mapping[str, Any],
    *,
    state_path: Path = DEFAULT_STATE_PATH,
    out_dir: Path = DEFAULT_LOG_DIR,
    window_size: int = DEFAULT_WINDOW,
    pattern_k: int = DEFAULT_PATTERN_K,
) -> Dict[str, Any]:
    state = _load_state(path=state_path)
    recent = [x for x in state.get("recent", []) if isinstance(x, Mapping)]
    compact = _compact_event(event)
    recent.append(compact)
    if len(recent) > max(1, int(window_size)):
        recent = recent[-max(1, int(window_size)) :]
    state["recent"] = recent

    summary = {"recorded": False, "pattern_key": "", "window_size": len(recent)}
    if len(recent) >= max(1, int(pattern_k)):
        key = _pattern_key(recent, k=pattern_k)
        strategy = str(compact.get("patch_strategy") or "none")
        stats = state.setdefault("pattern_strategy_stats", {})
        by_strategy = stats.setdefault(key, {})
        row = by_strategy.setdefault(strategy, {"success": 0.0, "fail": 0.0, "count": 0.0})
        row["count"] = float(row.get("count", 0.0)) + 1.0
        if bool(compact.get("success")):
            row["success"] = float(row.get("success", 0.0)) + 1.0
        else:
            row["fail"] = float(row.get("fail", 0.0)) + 1.0

        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"step_sequence_patterns_{datetime.now(timezone.utc).strftime('%Y%m%d')}.jsonl"
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sequence": recent,
            "sequence_key": key,
            "final_success": bool(compact.get("success")),
            "patch_strategy": strategy,
        }
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        summary["recorded"] = True
        summary["pattern_key"] = key

    _save_state(state, path=state_path)
    return summary


def sequence_prior_for_strategy(
    strategy: str,
    *,
    state_path: Path = DEFAULT_STATE_PATH,
    pattern_k: int = DEFAULT_PATTERN_K,
    min_trials: int = DEFAULT_MIN_TRIALS,
) -> float:
    state = _load_state(path=state_path)
    recent = [x for x in state.get("recent", []) if isinstance(x, Mapping)]
    if len(recent) < max(1, int(pattern_k)):
        return 0.0
    key = _pattern_key(recent, k=pattern_k)
    stats = state.get("pattern_strategy_stats", {})
    if not isinstance(stats, Mapping):
        return 0.0
    by_strategy = stats.get(key, {})
    if not isinstance(by_strategy, Mapping):
        return 0.0
    row = by_strategy.get(str(strategy), {})
    if not isinstance(row, Mapping):
        return 0.0
    count = float(row.get("count", 0.0) or 0.0)
    if count < float(min_trials):
        return 0.0
    success = float(row.get("success", 0.0) or 0.0)
    rate = success / count if count > 0 else 0.0
    return rate - 0.5

