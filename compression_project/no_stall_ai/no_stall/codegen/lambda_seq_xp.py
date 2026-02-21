from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping
import json


DEFAULT_LAMBDA_XP_PATH = Path("nostall_os/state/lambda_seq_xp.json")
DEFAULT_ALPHA = 0.05
DEFAULT_DECAY = 0.01


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _norm_alpha(value: Any) -> float:
    return _clip(_safe_float(value, DEFAULT_ALPHA), 0.005, 0.5)


def _norm_decay(value: Any) -> float:
    return _clip(_safe_float(value, DEFAULT_DECAY), 0.0, 0.5)


def _default_row() -> Dict[str, float]:
    return {
        "alpha": DEFAULT_ALPHA,
        "decay": DEFAULT_DECAY,
        "xp": 0.0,
        "success": 0.0,
        "fail": 0.0,
        "count": 0.0,
    }


def default_state() -> Dict[str, Dict[str, Dict[str, float]]]:
    return {"by_mode": {}, "by_cause": {}}


def load_lambda_seq_xp(path: Path = DEFAULT_LAMBDA_XP_PATH) -> Dict[str, Dict[str, Dict[str, float]]]:
    state = default_state()
    if not path.exists():
        return state
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return state
    if not isinstance(payload, Mapping):
        return state

    for axis in ("by_mode", "by_cause"):
        source = payload.get(axis, {})
        target: Dict[str, Dict[str, float]] = {}
        if isinstance(source, Mapping):
            for key, row in source.items():
                if not isinstance(row, Mapping):
                    continue
                d = _default_row()
                d["alpha"] = _norm_alpha(row.get("alpha", DEFAULT_ALPHA))
                d["decay"] = _norm_decay(row.get("decay", DEFAULT_DECAY))
                d["xp"] = _safe_float(row.get("xp", 0.0))
                d["success"] = max(0.0, _safe_float(row.get("success", 0.0)))
                d["fail"] = max(0.0, _safe_float(row.get("fail", 0.0)))
                d["count"] = max(0.0, _safe_float(row.get("count", d["success"] + d["fail"])))
                target[str(key)] = d
        state[axis] = target
    return state


def save_lambda_seq_xp(
    state: Mapping[str, Mapping[str, Mapping[str, Any]]],
    path: Path = DEFAULT_LAMBDA_XP_PATH,
) -> None:
    payload = {"by_mode": {}, "by_cause": {}}
    for axis in ("by_mode", "by_cause"):
        src = state.get(axis, {})
        out_axis: Dict[str, Dict[str, float]] = {}
        if isinstance(src, Mapping):
            for key, row in src.items():
                if not isinstance(row, Mapping):
                    continue
                out_axis[str(key)] = {
                    "alpha": _norm_alpha(row.get("alpha", DEFAULT_ALPHA)),
                    "decay": _norm_decay(row.get("decay", DEFAULT_DECAY)),
                    "xp": _safe_float(row.get("xp", 0.0)),
                    "success": max(0.0, _safe_float(row.get("success", 0.0))),
                    "fail": max(0.0, _safe_float(row.get("fail", 0.0))),
                    "count": max(0.0, _safe_float(row.get("count", 0.0))),
                }
        payload[axis] = out_axis
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_row(row: Dict[str, float], success: bool) -> Dict[str, float]:
    alpha = _norm_alpha(row.get("alpha", DEFAULT_ALPHA))
    decay = _norm_decay(row.get("decay", DEFAULT_DECAY))
    reward = 1.0 if success else -1.0
    row["xp"] = (_safe_float(row.get("xp", 0.0)) * (1.0 - decay)) + (alpha * reward)
    row["count"] = max(0.0, _safe_float(row.get("count", 0.0)) + 1.0)
    if success:
        row["success"] = max(0.0, _safe_float(row.get("success", 0.0)) + 1.0)
    else:
        row["fail"] = max(0.0, _safe_float(row.get("fail", 0.0)) + 1.0)
    row["alpha"] = alpha
    row["decay"] = decay
    return row


def update_lambda_seq_xp(
    *,
    mode: str,
    cause: str,
    success: bool,
    path: Path = DEFAULT_LAMBDA_XP_PATH,
) -> Dict[str, Dict[str, Dict[str, float]]]:
    state = load_lambda_seq_xp(path=path)
    by_mode = state.setdefault("by_mode", {})
    by_cause = state.setdefault("by_cause", {})
    mkey = str(mode or "unknown")
    ckey = str(cause or "unknown")
    by_mode[mkey] = _update_row(dict(by_mode.get(mkey, _default_row())), success)
    by_cause[ckey] = _update_row(dict(by_cause.get(ckey, _default_row())), success)
    save_lambda_seq_xp(state, path=path)
    return state


def success_rate(row: Mapping[str, Any]) -> float:
    s = _safe_float(row.get("success", 0.0))
    f = _safe_float(row.get("fail", 0.0))
    total = s + f
    if total <= 0:
        return 0.0
    return s / total

