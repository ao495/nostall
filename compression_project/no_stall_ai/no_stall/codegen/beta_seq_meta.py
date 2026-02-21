from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping, Tuple
import json


DEFAULT_BETA_META_PATH = Path("nostall_os/state/beta_seq_meta.json")

DEFAULT_ALPHA = 0.03
DEFAULT_DECAY = 0.02
DEFAULT_BASE_BETA = 0.10
DEFAULT_BETA_GAIN = 0.15

BASE_BETA_MIN = 0.0
BASE_BETA_MAX = 0.2
BETA_GAIN_MIN = 0.05
BETA_GAIN_MAX = 0.3


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _norm_alpha(value: Any) -> float:
    return _clip(_safe_float(value, DEFAULT_ALPHA), 0.005, 0.2)


def _norm_decay(value: Any) -> float:
    return _clip(_safe_float(value, DEFAULT_DECAY), 0.0, 0.2)


def _default_row() -> Dict[str, float]:
    return {
        "base_beta": DEFAULT_BASE_BETA,
        "beta_gain": DEFAULT_BETA_GAIN,
        "alpha": DEFAULT_ALPHA,
        "decay": DEFAULT_DECAY,
        "xp": 0.0,
        "count": 0.0,
        "success": 0.0,
        "fail": 0.0,
    }


def default_state() -> Dict[str, Dict[str, Dict[str, float]]]:
    return {"mode": {}, "cause": {}}


def load_beta_seq_meta(path: Path = DEFAULT_BETA_META_PATH) -> Dict[str, Dict[str, Dict[str, float]]]:
    state = default_state()
    if not path.exists():
        return state
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return state
    if not isinstance(payload, Mapping):
        return state
    for axis in ("mode", "cause"):
        src = payload.get(axis, {})
        out: Dict[str, Dict[str, float]] = {}
        if isinstance(src, Mapping):
            for key, row in src.items():
                if not isinstance(row, Mapping):
                    continue
                d = _default_row()
                d["base_beta"] = _clip(_safe_float(row.get("base_beta", DEFAULT_BASE_BETA)), BASE_BETA_MIN, BASE_BETA_MAX)
                d["beta_gain"] = _clip(_safe_float(row.get("beta_gain", DEFAULT_BETA_GAIN)), BETA_GAIN_MIN, BETA_GAIN_MAX)
                d["alpha"] = _norm_alpha(row.get("alpha", DEFAULT_ALPHA))
                d["decay"] = _norm_decay(row.get("decay", DEFAULT_DECAY))
                d["xp"] = _safe_float(row.get("xp", 0.0))
                d["count"] = max(0.0, _safe_float(row.get("count", 0.0)))
                d["success"] = max(0.0, _safe_float(row.get("success", 0.0)))
                d["fail"] = max(0.0, _safe_float(row.get("fail", 0.0)))
                out[str(key)] = d
        state[axis] = out
    return state


def save_beta_seq_meta(
    state: Mapping[str, Mapping[str, Mapping[str, Any]]],
    path: Path = DEFAULT_BETA_META_PATH,
) -> None:
    payload = {"mode": {}, "cause": {}}
    for axis in ("mode", "cause"):
        src = state.get(axis, {})
        out: Dict[str, Dict[str, float]] = {}
        if isinstance(src, Mapping):
            for key, row in src.items():
                if not isinstance(row, Mapping):
                    continue
                out[str(key)] = {
                    "base_beta": _clip(_safe_float(row.get("base_beta", DEFAULT_BASE_BETA)), BASE_BETA_MIN, BASE_BETA_MAX),
                    "beta_gain": _clip(_safe_float(row.get("beta_gain", DEFAULT_BETA_GAIN)), BETA_GAIN_MIN, BETA_GAIN_MAX),
                    "alpha": _norm_alpha(row.get("alpha", DEFAULT_ALPHA)),
                    "decay": _norm_decay(row.get("decay", DEFAULT_DECAY)),
                    "xp": _safe_float(row.get("xp", 0.0)),
                    "count": max(0.0, _safe_float(row.get("count", 0.0))),
                    "success": max(0.0, _safe_float(row.get("success", 0.0))),
                    "fail": max(0.0, _safe_float(row.get("fail", 0.0))),
                }
        payload[axis] = out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_row(row: Dict[str, float], success: bool, drift_after: float, lambda_seq_used: float) -> Dict[str, float]:
    alpha = _norm_alpha(row.get("alpha", DEFAULT_ALPHA))
    decay = _norm_decay(row.get("decay", DEFAULT_DECAY))
    reward = 1.0 if success else -1.0
    drift_penalty = max(0.0, min(1.0, drift_after))
    gain_factor = max(0.0, min(2.0, abs(lambda_seq_used - 0.15) * 5.0))

    reward_base = reward - (0.3 * drift_penalty)
    reward_gain = reward * (1.0 + gain_factor) - (0.2 * drift_penalty)

    row["xp"] = (_safe_float(row.get("xp", 0.0)) * (1.0 - decay)) + (alpha * reward)
    row["base_beta"] = _clip(
        (_safe_float(row.get("base_beta", DEFAULT_BASE_BETA)) * (1.0 - decay)) + (alpha * reward_base * 0.1),
        BASE_BETA_MIN,
        BASE_BETA_MAX,
    )
    row["beta_gain"] = _clip(
        (_safe_float(row.get("beta_gain", DEFAULT_BETA_GAIN)) * (1.0 - decay)) + (alpha * reward_gain * 0.15),
        BETA_GAIN_MIN,
        BETA_GAIN_MAX,
    )
    row["count"] = max(0.0, _safe_float(row.get("count", 0.0)) + 1.0)
    if success:
        row["success"] = max(0.0, _safe_float(row.get("success", 0.0)) + 1.0)
    else:
        row["fail"] = max(0.0, _safe_float(row.get("fail", 0.0)) + 1.0)
    row["alpha"] = alpha
    row["decay"] = decay
    return row


def update_beta_seq_meta(
    *,
    mode: str,
    cause: str,
    success: bool,
    drift_after: float = 0.0,
    lambda_seq_used: float = 0.15,
    alpha_override: float | None = None,
    decay_override: float | None = None,
    path: Path = DEFAULT_BETA_META_PATH,
) -> Dict[str, Dict[str, Dict[str, float]]]:
    state = load_beta_seq_meta(path=path)
    mode_key = str(mode or "unknown")
    cause_key = str(cause or "unknown")
    mode_rows = state.setdefault("mode", {})
    cause_rows = state.setdefault("cause", {})
    mode_row = dict(mode_rows.get(mode_key, _default_row()))
    cause_row = dict(cause_rows.get(cause_key, _default_row()))
    if alpha_override is not None:
        mode_row["alpha"] = _norm_alpha(alpha_override)
        cause_row["alpha"] = _norm_alpha(alpha_override)
    if decay_override is not None:
        mode_row["decay"] = _norm_decay(decay_override)
        cause_row["decay"] = _norm_decay(decay_override)
    mode_rows[mode_key] = _update_row(
        mode_row,
        success=success,
        drift_after=drift_after,
        lambda_seq_used=lambda_seq_used,
    )
    cause_rows[cause_key] = _update_row(
        cause_row,
        success=success,
        drift_after=drift_after,
        lambda_seq_used=lambda_seq_used,
    )
    save_beta_seq_meta(state, path=path)
    return state


def resolve_beta_meta(
    *,
    mode: str,
    cause: str,
    path: Path = DEFAULT_BETA_META_PATH,
) -> Tuple[float, float, float, float]:
    state = load_beta_seq_meta(path=path)
    m = (state.get("mode", {}) or {}).get(str(mode or "unknown"), {})
    c = (state.get("cause", {}) or {}).get(str(cause or "unknown"), {})
    base_mode = _clip(_safe_float(m.get("base_beta", DEFAULT_BASE_BETA)), BASE_BETA_MIN, BASE_BETA_MAX)
    gain_mode = _clip(_safe_float(m.get("beta_gain", DEFAULT_BETA_GAIN)), BETA_GAIN_MIN, BETA_GAIN_MAX)
    base_cause = _clip(_safe_float(c.get("base_beta", DEFAULT_BASE_BETA)), BASE_BETA_MIN, BASE_BETA_MAX)
    gain_cause = _clip(_safe_float(c.get("beta_gain", DEFAULT_BETA_GAIN)), BETA_GAIN_MIN, BETA_GAIN_MAX)
    return base_mode, gain_mode, base_cause, gain_cause
