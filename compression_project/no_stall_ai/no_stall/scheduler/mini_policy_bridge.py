from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


DEFAULT_WEIGHTS_STATE_PATH = Path("no_stall/scheduler/scheduler_weights.json")
DEFAULT_PLAN_PATH = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_MINI_POLICY_PATH = Path("no_stall/scheduler/mini_policy.json")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def build_mini_policy_snapshot(
    *,
    weights_state_json: Path | None = None,
    scheduler_plan_json: Path | None = None,
    out_json: Path | None = None,
) -> Path:
    ws = _read_json(weights_state_json or DEFAULT_WEIGHTS_STATE_PATH)
    plan = _read_json(scheduler_plan_json or DEFAULT_PLAN_PATH)

    weights = ws.get("weights", {}) if isinstance(ws.get("weights"), dict) else {}
    inputs = plan.get("inputs", {}) if isinstance(plan.get("inputs"), dict) else {}
    payload = {
        "version": "v1.8-mini-policy",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scheduler_weights": {k: _safe_float(v, 0.0) for k, v in weights.items()},
        "alpha": _safe_float(ws.get("alpha", 0.05), 0.05),
        "context": {
            "match_rate": _safe_float(inputs.get("zero_api_match_rate", 0.0), 0.0),
            "role_ratio_diff": _safe_float(inputs.get("role_ratio_diff", 0.0), 0.0),
            "revision_recent": _safe_float(inputs.get("revision_recent", 0.0), 0.0),
            "failure_count_recent": _safe_float(inputs.get("failure_count_recent", 0.0), 0.0),
        },
    }

    out = out_json or DEFAULT_MINI_POLICY_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def load_mini_policy_snapshot(*, mini_policy_json: Path | None = None) -> Dict[str, Any]:
    p = mini_policy_json or DEFAULT_MINI_POLICY_PATH
    data = _read_json(p)
    if data:
        return data
    # Best-effort: build on demand from scheduler artifacts.
    try:
        build_mini_policy_snapshot(out_json=p)
    except Exception:
        return {}
    return _read_json(p)

