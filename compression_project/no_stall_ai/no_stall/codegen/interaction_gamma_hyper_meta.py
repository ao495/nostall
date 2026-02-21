from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


DEFAULT_INTERACTION_GAMMA_HYPER_PATH = Path("nostall_os/state/interaction_gamma_hyper_xp.json")

BASE_ALPHA = 0.08
BASE_DECAY = 0.03
HYPER_ALPHA = 0.05
HYPER_DECAY = 0.02
GAIN_ALPHA = 0.12
GAIN_DECAY = 0.08

ALPHA_MIN = 0.01
ALPHA_MAX = 0.25
DECAY_MIN = 0.0
DECAY_MAX = 0.15


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _default_state() -> dict[str, Any]:
    return {"mode": {}, "cause": {}}


def _default_row() -> dict[str, float]:
    return {
        "alpha": BASE_ALPHA,
        "decay": BASE_DECAY,
        "xp_alpha": 0.0,
        "xp_decay": 0.0,
        "count": 0.0,
    }


def load_interaction_gamma_hyper_meta(path: Path = DEFAULT_INTERACTION_GAMMA_HYPER_PATH) -> dict[str, Any]:
    if not path.exists():
        return _default_state()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _default_state()
    if not isinstance(payload, dict):
        return _default_state()
    payload.setdefault("mode", {})
    payload.setdefault("cause", {})
    return payload


def save_interaction_gamma_hyper_meta(
    state: Mapping[str, Any],
    path: Path = DEFAULT_INTERACTION_GAMMA_HYPER_PATH,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_row(
    row: Mapping[str, Any],
    reward_alpha: float,
    reward_decay: float,
) -> dict[str, float]:
    alpha = float(row.get("alpha", BASE_ALPHA))
    decay = float(row.get("decay", BASE_DECAY))
    xp_alpha = float(row.get("xp_alpha", 0.0))
    xp_decay = float(row.get("xp_decay", 0.0))
    count = float(row.get("count", 0.0))

    xp_alpha_new = (xp_alpha * (1.0 - HYPER_DECAY)) + (HYPER_ALPHA * float(reward_alpha))
    xp_decay_new = (xp_decay * (1.0 - HYPER_DECAY)) + (HYPER_ALPHA * float(reward_decay))

    alpha_new = _clamp(BASE_ALPHA + (xp_alpha_new * GAIN_ALPHA), ALPHA_MIN, ALPHA_MAX)
    decay_new = _clamp(BASE_DECAY + (xp_decay_new * GAIN_DECAY), DECAY_MIN, DECAY_MAX)
    return {
        "alpha": alpha_new,
        "decay": decay_new,
        "xp_alpha": xp_alpha_new,
        "xp_decay": xp_decay_new,
        "count": count + 1.0,
    }


def update_interaction_gamma_hyper_meta(
    *,
    mode: str,
    cause: str,
    reward_alpha: float,
    reward_decay: float,
    path: Path = DEFAULT_INTERACTION_GAMMA_HYPER_PATH,
) -> dict[str, Any]:
    state = load_interaction_gamma_hyper_meta(path=path)
    mode_key = str(mode or "unknown")
    cause_key = str(cause or "unknown")
    mode_map = state.setdefault("mode", {})
    cause_map = state.setdefault("cause", {})
    mode_row = dict(mode_map.get(mode_key) or _default_row())
    cause_row = dict(cause_map.get(cause_key) or _default_row())
    mode_map[mode_key] = _update_row(mode_row, reward_alpha=reward_alpha, reward_decay=reward_decay)
    cause_map[cause_key] = _update_row(cause_row, reward_alpha=reward_alpha, reward_decay=reward_decay)
    save_interaction_gamma_hyper_meta(state, path=path)
    return state


def resolve_interaction_gamma_hyper_params(
    *,
    mode: str,
    cause: str,
    path: Path = DEFAULT_INTERACTION_GAMMA_HYPER_PATH,
) -> tuple[float, float, float, float]:
    state = load_interaction_gamma_hyper_meta(path=path)
    mode_row = ((state.get("mode") or {}).get(str(mode or "unknown")) or _default_row())
    cause_row = ((state.get("cause") or {}).get(str(cause or "unknown")) or _default_row())
    return (
        _clamp(float(mode_row.get("alpha", BASE_ALPHA)), ALPHA_MIN, ALPHA_MAX),
        _clamp(float(mode_row.get("decay", BASE_DECAY)), DECAY_MIN, DECAY_MAX),
        _clamp(float(cause_row.get("alpha", BASE_ALPHA)), ALPHA_MIN, ALPHA_MAX),
        _clamp(float(cause_row.get("decay", BASE_DECAY)), DECAY_MIN, DECAY_MAX),
    )
