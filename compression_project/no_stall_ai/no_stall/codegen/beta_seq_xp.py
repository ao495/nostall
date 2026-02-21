from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping
import json
import math


DEFAULT_BETA_XP_PATH = Path("nostall_os/state/beta_seq_xp.json")
DEFAULT_ALPHA = 0.06
DEFAULT_DECAY = 0.02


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
        "xp": 0.0,
        "alpha": DEFAULT_ALPHA,
        "decay": DEFAULT_DECAY,
        "count": 0.0,
        "success": 0.0,
        "fail": 0.0,
    }


def default_state() -> Dict[str, Dict[str, Dict[str, float]]]:
    return {"beta_mode": {}, "beta_cause": {}}


def load_beta_seq_xp(path: Path = DEFAULT_BETA_XP_PATH) -> Dict[str, Dict[str, Dict[str, float]]]:
    state = default_state()
    if not path.exists():
        return state
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return state
    if not isinstance(payload, Mapping):
        return state
    for axis in ("beta_mode", "beta_cause"):
        src = payload.get(axis, {})
        out: Dict[str, Dict[str, float]] = {}
        if isinstance(src, Mapping):
            for key, row in src.items():
                if not isinstance(row, Mapping):
                    continue
                d = _default_row()
                d["xp"] = _safe_float(row.get("xp", 0.0))
                d["alpha"] = _norm_alpha(row.get("alpha", DEFAULT_ALPHA))
                d["decay"] = _norm_decay(row.get("decay", DEFAULT_DECAY))
                d["count"] = max(0.0, _safe_float(row.get("count", 0.0)))
                d["success"] = max(0.0, _safe_float(row.get("success", 0.0)))
                d["fail"] = max(0.0, _safe_float(row.get("fail", 0.0)))
                out[str(key)] = d
        state[axis] = out
    return state


def save_beta_seq_xp(
    state: Mapping[str, Mapping[str, Mapping[str, Any]]],
    path: Path = DEFAULT_BETA_XP_PATH,
) -> None:
    payload = {"beta_mode": {}, "beta_cause": {}}
    for axis in ("beta_mode", "beta_cause"):
        src = state.get(axis, {})
        out: Dict[str, Dict[str, float]] = {}
        if isinstance(src, Mapping):
            for key, row in src.items():
                if not isinstance(row, Mapping):
                    continue
                out[str(key)] = {
                    "xp": _safe_float(row.get("xp", 0.0)),
                    "alpha": _norm_alpha(row.get("alpha", DEFAULT_ALPHA)),
                    "decay": _norm_decay(row.get("decay", DEFAULT_DECAY)),
                    "count": max(0.0, _safe_float(row.get("count", 0.0))),
                    "success": max(0.0, _safe_float(row.get("success", 0.0))),
                    "fail": max(0.0, _safe_float(row.get("fail", 0.0))),
                }
        payload[axis] = out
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


def update_beta_seq_xp(
    *,
    mode: str,
    cause: str,
    success: bool,
    path: Path = DEFAULT_BETA_XP_PATH,
) -> Dict[str, Dict[str, Dict[str, float]]]:
    state = load_beta_seq_xp(path=path)
    bm = state.setdefault("beta_mode", {})
    bc = state.setdefault("beta_cause", {})
    mkey = str(mode or "unknown")
    ckey = str(cause or "unknown")
    bm[mkey] = _update_row(dict(bm.get(mkey, _default_row())), success)
    bc[ckey] = _update_row(dict(bc.get(ckey, _default_row())), success)
    save_beta_seq_xp(state, path=path)
    return state


def beta_final(
    *,
    axis: str,
    key: str,
    path: Path = DEFAULT_BETA_XP_PATH,
    base_beta: float = 0.10,
    beta_gain: float = 0.15,
    min_trials: float = 20.0,
) -> float:
    state = load_beta_seq_xp(path=path)
    row = (state.get(axis, {}) or {}).get(str(key or "unknown"), {})
    if not isinstance(row, Mapping):
        return _clip(base_beta, 0.0, 0.3)
    count = max(0.0, _safe_float(row.get("count", 0.0)))
    conf = min(1.0, count / max(1.0, min_trials))
    xp_norm = math.tanh(_safe_float(row.get("xp", 0.0)))
    beta = base_beta + (xp_norm * beta_gain * conf)
    return _clip(beta, 0.0, 0.3)

