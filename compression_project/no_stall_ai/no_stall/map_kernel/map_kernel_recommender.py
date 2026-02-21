from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from .map_kernel_logger import append_jsonl
from .map_kernel_processor import process_input
from .map_kernel_state_manager import (
    DEFAULT_LOG_PATH,
    DEFAULT_RECOMMEND_PATH,
    DEFAULT_STATE_PATH,
    load_state,
    save_state,
)


def _safe_row(row: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(row)
    out.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    out.setdefault("mini_id", "unknown")
    out.setdefault("cycle_id", "")
    out.setdefault("input_summary", "")
    out.setdefault("result", "")
    out.setdefault("score", 0.0)
    out.setdefault("drift", 0.0)
    out.setdefault("runtime_ms", 0.0)
    out.setdefault("mode_used", "unknown")
    out.setdefault("law_hits", {})
    return out


def run_kernel_cycle(
    input_contract: Dict[str, Any],
    *,
    state_path: Path | None = None,
    log_path: Path | None = None,
    recommendation_path: Path | None = None,
) -> Dict[str, Any]:
    st_path = state_path or DEFAULT_STATE_PATH
    lg_path = log_path or DEFAULT_LOG_PATH
    rc_path = recommendation_path or DEFAULT_RECOMMEND_PATH

    state = load_state(st_path)
    row = _safe_row(input_contract)
    state, output = process_input(state, row)
    save_state(state, st_path)

    append_jsonl(
        lg_path,
        {
            "input": row,
            "output": output,
        },
    )

    rc_path.parent.mkdir(parents=True, exist_ok=True)
    rc_path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


def get_latest_recommendation(path: Path | None = None) -> Dict[str, Any]:
    target = path or DEFAULT_RECOMMEND_PATH
    if not target.exists():
        return {}
    try:
        obj = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def get_latest_kernel_bias(path: Path | None = None) -> Dict[str, float]:
    """Return law-bias map from latest recommendation for router-side blending."""
    rec = get_latest_recommendation(path)
    lb = rec.get("law_bias", {}) if isinstance(rec, dict) else {}
    if not isinstance(lb, dict):
        return {}
    out: Dict[str, float] = {}
    for k, v in lb.items():
        try:
            out[str(k)] = float(v)
        except (TypeError, ValueError):
            continue
    return out
