from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping
import json


DEFAULT_STATE_PATH = Path("nostall_os/state/step_interaction_graph.json")
DEFAULT_LOG_DIR = Path("nostall_os/parallel_logs")
DEFAULT_WINDOW = 5
DEFAULT_MIN_TRIALS = 10


def _load_state(path: Path = DEFAULT_STATE_PATH) -> Dict[str, Any]:
    if not path.exists():
        return {"recent": [], "edge_strategy_stats": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"recent": [], "edge_strategy_stats": {}}
    if not isinstance(payload, dict):
        return {"recent": [], "edge_strategy_stats": {}}
    payload.setdefault("recent", [])
    payload.setdefault("edge_strategy_stats", {})
    return payload


def _save_state(state: Mapping[str, Any], path: Path = DEFAULT_STATE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _compact_event(event: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "node": str(event.get("node") or "unknown"),
        "failure_type": str(event.get("failure_type") or "unknown"),
        "router_cause": str(event.get("router_dominant_cause") or "unknown"),
        "strategy_mode": str(event.get("strategy_mode") or "unknown"),
        "patch_strategy": str(event.get("patch_strategy") or "none"),
        "success": bool(event.get("success")),
    }


def _edge_keys(prev_evt: Mapping[str, Any], curr_evt: Mapping[str, Any]) -> list[str]:
    return [
        f"cause:{prev_evt.get('router_cause', 'unknown')}->{curr_evt.get('router_cause', 'unknown')}",
        f"strategy:{prev_evt.get('patch_strategy', 'none')}->{curr_evt.get('patch_strategy', 'none')}",
        f"mode_failure:{prev_evt.get('strategy_mode', 'unknown')}->{curr_evt.get('failure_type', 'unknown')}",
    ]


def record_step_interaction_event(
    event: Mapping[str, Any],
    *,
    state_path: Path = DEFAULT_STATE_PATH,
    out_dir: Path = DEFAULT_LOG_DIR,
    window_size: int = DEFAULT_WINDOW,
) -> Dict[str, Any]:
    state = _load_state(path=state_path)
    recent = [x for x in state.get("recent", []) if isinstance(x, Mapping)]
    compact = _compact_event(event)
    edges_written: list[str] = []
    edge_stats = state.setdefault("edge_strategy_stats", {})
    if recent:
        prev_evt = recent[-1]
        edge_keys = _edge_keys(prev_evt, compact)
        strategy = str(compact.get("patch_strategy") or "none")
        for edge in edge_keys:
            by_strategy = edge_stats.setdefault(edge, {})
            row = by_strategy.setdefault(strategy, {"success": 0.0, "fail": 0.0, "count": 0.0})
            row["count"] = float(row.get("count", 0.0)) + 1.0
            if bool(compact.get("success")):
                row["success"] = float(row.get("success", 0.0)) + 1.0
            else:
                row["fail"] = float(row.get("fail", 0.0)) + 1.0
            edges_written.append(edge)

        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"step_interaction_edges_{datetime.now(timezone.utc).strftime('%Y%m%d')}.jsonl"
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "prev": dict(prev_evt),
            "curr": dict(compact),
            "edges": edge_keys,
            "patch_strategy": strategy,
            "success": bool(compact.get("success")),
        }
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")

    recent.append(compact)
    if len(recent) > max(1, int(window_size)):
        recent = recent[-max(1, int(window_size)) :]
    state["recent"] = recent
    _save_state(state, path=state_path)
    return {"recorded": bool(edges_written), "edges": edges_written, "window_size": len(recent)}


def interaction_prior_for_strategy(
    strategy: str,
    *,
    failure_type: str,
    router_cause: str,
    strategy_mode: str,
    state_path: Path = DEFAULT_STATE_PATH,
    min_trials: int = DEFAULT_MIN_TRIALS,
) -> float:
    state = _load_state(path=state_path)
    recent = [x for x in state.get("recent", []) if isinstance(x, Mapping)]
    if not recent:
        return 0.0
    prev_evt = recent[-1]
    hypothetical = {
        "failure_type": str(failure_type or "unknown"),
        "router_cause": str(router_cause or "unknown"),
        "strategy_mode": str(strategy_mode or "unknown"),
        "patch_strategy": str(strategy or "none"),
    }
    edge_keys = _edge_keys(prev_evt, hypothetical)
    edge_stats = state.get("edge_strategy_stats", {})
    if not isinstance(edge_stats, Mapping):
        return 0.0

    priors: list[float] = []
    for edge in edge_keys:
        by_strategy = edge_stats.get(edge, {})
        if not isinstance(by_strategy, Mapping):
            continue
        row = by_strategy.get(str(strategy), {})
        if not isinstance(row, Mapping):
            continue
        count = float(row.get("count", 0.0) or 0.0)
        if count < float(min_trials):
            continue
        success = float(row.get("success", 0.0) or 0.0)
        rate = success / count if count > 0 else 0.0
        priors.append(rate - 0.5)
    if not priors:
        return 0.0
    return sum(priors) / len(priors)
