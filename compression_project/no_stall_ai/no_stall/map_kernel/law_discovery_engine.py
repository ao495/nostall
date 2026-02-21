from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .law_candidate_selector import apply_rule_candidates
from .map_kernel_state_manager import DEFAULT_STATE_PATH, load_state, save_state


DEFAULT_STEP_LOG_ROOT = Path("nostall_os/parallel_logs")
DEFAULT_CANDIDATES_PATH = Path("no_stall/map_kernel/law_candidates_latest.json")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _load_recent_rows(log_root: Path, max_records: int) -> List[Dict[str, Any]]:
    files = sorted(log_root.glob("step_logic_metrics_*.jsonl"))
    if not files:
        return []
    rows: List[Dict[str, Any]] = []
    for fp in reversed(files):
        try:
            lines = fp.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            if len(rows) >= max_records:
                break
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                rows.append(row)
        if len(rows) >= max_records:
            break
    rows.reverse()
    return rows


def _extract_mode(row: Dict[str, Any]) -> str:
    for key in ("mode_after_meta_policy", "strategy_mode", "router_mode"):
        v = str(row.get(key, "")).strip()
        if v:
            return v
    return "default"


def discover_rule_candidates(
    *,
    log_root: Path | None = None,
    max_records: int = 500,
    min_confidence: float = 0.55,
    max_candidates: int = 3,
) -> Dict[str, Any]:
    root = log_root or DEFAULT_STEP_LOG_ROOT
    rows = _load_recent_rows(root, max_records=max_records)
    if not rows:
        return {"generated_at": datetime.now(timezone.utc).isoformat(), "rows": 0, "candidates": []}

    global_success = sum(1.0 if bool(r.get("success")) else 0.0 for r in rows) / len(rows)
    global_drift = sum(_safe_float((r.get("metrics") or {}).get("drift_after")) for r in rows) / len(rows)
    global_runtime = sum(_safe_float((r.get("kernel_reward_signal") or {}).get("runtime_eff")) for r in rows) / len(rows)

    by_mode: Dict[str, Dict[str, float]] = {}
    for r in rows:
        mode = _extract_mode(r)
        agg = by_mode.setdefault(mode, {"n": 0.0, "success": 0.0, "drift": 0.0, "runtime": 0.0})
        agg["n"] += 1.0
        agg["success"] += 1.0 if bool(r.get("success")) else 0.0
        agg["drift"] += _safe_float((r.get("metrics") or {}).get("drift_after"))
        agg["runtime"] += _safe_float((r.get("kernel_reward_signal") or {}).get("runtime_eff"))

    scored: List[Dict[str, Any]] = []
    for mode, agg in by_mode.items():
        n = int(agg["n"])
        if n < 3:
            continue
        mode_success = agg["success"] / n
        mode_drift = agg["drift"] / n
        mode_runtime = agg["runtime"] / n
        success_gain = mode_success - global_success
        drift_gain = global_drift - mode_drift
        runtime_gain = mode_runtime - global_runtime
        pattern_score = 0.7 * success_gain - 0.5 * drift_gain + 0.2 * runtime_gain
        confidence = max(0.0, min(1.0, 0.5 + pattern_score))
        scored.append(
            {
                "mode": mode,
                "n": n,
                "pattern_score": pattern_score,
                "confidence": confidence,
                "success_gain": success_gain,
                "drift_gain": drift_gain,
            }
        )

    scored.sort(key=lambda x: x["pattern_score"], reverse=True)
    candidates: List[Dict[str, Any]] = []
    for i, item in enumerate(scored):
        if len(candidates) >= max_candidates:
            break
        if float(item["confidence"]) < min_confidence:
            continue
        mode = str(item["mode"])
        rid = f"auto_mode_{mode}_{datetime.now().strftime('%Y%m%d')}_{i+1}"
        candidates.append(
            {
                "id": rid,
                "if": {"drift_gt": round(max(0.2, global_drift + 0.05), 4)},
                "then": {"next_mode": mode},
                "weight": 0.05,
                "enabled": True,
                "source": "auto",
                "confidence": round(float(item["confidence"]), 6),
                "meta": {
                    "support": int(item["n"]),
                    "pattern_score": round(float(item["pattern_score"]), 6),
                    "success_gain": round(float(item["success_gain"]), 6),
                    "drift_gain": round(float(item["drift_gain"]), 6),
                },
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "rows": len(rows),
        "global": {
            "success": round(global_success, 6),
            "drift": round(global_drift, 6),
            "runtime_eff": round(global_runtime, 6),
        },
        "candidates": candidates,
    }


def run_law_discovery_cycle(
    *,
    state_path: Path | None = None,
    log_root: Path | None = None,
    candidates_path: Path | None = None,
    max_records: int = 500,
) -> Dict[str, Any]:
    payload = discover_rule_candidates(log_root=log_root, max_records=max_records)
    state = load_state(state_path or DEFAULT_STATE_PATH)
    state = apply_rule_candidates(state, payload.get("candidates", []))
    save_state(state, state_path or DEFAULT_STATE_PATH)

    out_path = candidates_path or DEFAULT_CANDIDATES_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload

