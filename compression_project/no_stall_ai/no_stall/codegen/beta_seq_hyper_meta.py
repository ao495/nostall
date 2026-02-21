from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping, Tuple
import json


DEFAULT_BETA_HYPER_PATH = Path("nostall_os/state/beta_seq_hyper_xp.json")

DEFAULT_ALPHA = 0.03
DEFAULT_DECAY = 0.02
DEFAULT_META_LR_ALPHA = 0.02
DEFAULT_META_LR_DECAY = 0.02

ALPHA_MIN = 0.0
ALPHA_MAX = 0.2
DECAY_MIN = 0.0
DECAY_MAX = 0.2


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _default_row() -> Dict[str, float]:
    return {
        "alpha": DEFAULT_ALPHA,
        "decay": DEFAULT_DECAY,
        "xp_alpha": 0.0,
        "xp_decay": 0.0,
        "count": 0.0,
    }


def default_state() -> Dict[str, Dict[str, Dict[str, float]]]:
    return {"mode": {}, "cause": {}}


def load_beta_seq_hyper_meta(path: Path = DEFAULT_BETA_HYPER_PATH) -> Dict[str, Dict[str, Dict[str, float]]]:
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
                out[str(key)] = {
                    "alpha": _clip(_safe_float(row.get("alpha", DEFAULT_ALPHA)), ALPHA_MIN, ALPHA_MAX),
                    "decay": _clip(_safe_float(row.get("decay", DEFAULT_DECAY)), DECAY_MIN, DECAY_MAX),
                    "xp_alpha": _safe_float(row.get("xp_alpha", 0.0)),
                    "xp_decay": _safe_float(row.get("xp_decay", 0.0)),
                    "count": max(0.0, _safe_float(row.get("count", 0.0))),
                }
        state[axis] = out
    return state


def save_beta_seq_hyper_meta(
    state: Mapping[str, Mapping[str, Mapping[str, Any]]],
    path: Path = DEFAULT_BETA_HYPER_PATH,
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
                    "alpha": _clip(_safe_float(row.get("alpha", DEFAULT_ALPHA)), ALPHA_MIN, ALPHA_MAX),
                    "decay": _clip(_safe_float(row.get("decay", DEFAULT_DECAY)), DECAY_MIN, DECAY_MAX),
                    "xp_alpha": _safe_float(row.get("xp_alpha", 0.0)),
                    "xp_decay": _safe_float(row.get("xp_decay", 0.0)),
                    "count": max(0.0, _safe_float(row.get("count", 0.0))),
                }
        payload[axis] = out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_row(row: Dict[str, float], reward_alpha: float, reward_decay: float) -> Dict[str, float]:
    alpha = _clip(_safe_float(row.get("alpha", DEFAULT_ALPHA)), ALPHA_MIN, ALPHA_MAX)
    decay = _clip(_safe_float(row.get("decay", DEFAULT_DECAY)), DECAY_MIN, DECAY_MAX)
    reward_alpha = _clip(reward_alpha, -1.0, 1.0)
    reward_decay = _clip(reward_decay, -1.0, 1.0)

    xp_alpha = (_safe_float(row.get("xp_alpha", 0.0)) * (1.0 - decay)) + (alpha * reward_alpha)
    xp_decay = (_safe_float(row.get("xp_decay", 0.0)) * (1.0 - decay)) + (alpha * reward_decay)

    next_alpha = (alpha * (1.0 - decay)) + (DEFAULT_META_LR_ALPHA * reward_alpha)
    next_decay = (decay * (1.0 - decay)) + (DEFAULT_META_LR_DECAY * reward_decay)

    row["xp_alpha"] = xp_alpha
    row["xp_decay"] = xp_decay
    row["alpha"] = _clip(next_alpha, ALPHA_MIN, ALPHA_MAX)
    row["decay"] = _clip(next_decay, DECAY_MIN, DECAY_MAX)
    row["count"] = max(0.0, _safe_float(row.get("count", 0.0)) + 1.0)
    return row


def update_beta_seq_hyper_meta(
    *,
    mode: str,
    cause: str,
    reward_alpha: float,
    reward_decay: float,
    path: Path = DEFAULT_BETA_HYPER_PATH,
) -> Dict[str, Dict[str, Dict[str, float]]]:
    state = load_beta_seq_hyper_meta(path=path)
    mode_key = str(mode or "unknown")
    cause_key = str(cause or "unknown")
    mode_rows = state.setdefault("mode", {})
    cause_rows = state.setdefault("cause", {})
    mode_rows[mode_key] = _update_row(dict(mode_rows.get(mode_key, _default_row())), reward_alpha, reward_decay)
    cause_rows[cause_key] = _update_row(dict(cause_rows.get(cause_key, _default_row())), reward_alpha, reward_decay)
    save_beta_seq_hyper_meta(state, path=path)
    return state


def resolve_hyper_params(
    *,
    mode: str,
    cause: str,
    path: Path = DEFAULT_BETA_HYPER_PATH,
) -> Tuple[float, float, float, float]:
    state = load_beta_seq_hyper_meta(path=path)
    m = (state.get("mode", {}) or {}).get(str(mode or "unknown"), _default_row())
    c = (state.get("cause", {}) or {}).get(str(cause or "unknown"), _default_row())
    mode_alpha = _clip(_safe_float(m.get("alpha", DEFAULT_ALPHA)), ALPHA_MIN, ALPHA_MAX)
    mode_decay = _clip(_safe_float(m.get("decay", DEFAULT_DECAY)), DECAY_MIN, DECAY_MAX)
    cause_alpha = _clip(_safe_float(c.get("alpha", DEFAULT_ALPHA)), ALPHA_MIN, ALPHA_MAX)
    cause_decay = _clip(_safe_float(c.get("decay", DEFAULT_DECAY)), DECAY_MIN, DECAY_MAX)
    return mode_alpha, mode_decay, cause_alpha, cause_decay

