from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


DEFAULT_INTERACTION_GAMMA_XP_PATH = Path("nostall_os/state/interaction_gamma_xp.json")
DEFAULT_ALPHA = 0.08
DEFAULT_DECAY = 0.03
XP_MIN = -0.1
XP_MAX = 0.3
BASE_GAMMA = 0.05
GAMMA_GAIN = 0.7
GAMMA_MIN = 0.0
GAMMA_MAX = 0.4


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _default_state() -> dict[str, Any]:
    return {"mode": {}, "cause": {}}


def _default_row() -> dict[str, float]:
    return {"xp": 0.0, "trials": 0.0, "alpha": DEFAULT_ALPHA, "decay": DEFAULT_DECAY}


def load_interaction_gamma_xp(path: Path = DEFAULT_INTERACTION_GAMMA_XP_PATH) -> dict[str, Any]:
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


def save_interaction_gamma_xp(state: Mapping[str, Any], path: Path = DEFAULT_INTERACTION_GAMMA_XP_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_row(row: Mapping[str, Any], reward: float) -> dict[str, float]:
    alpha = float(row.get("alpha", DEFAULT_ALPHA))
    decay = float(row.get("decay", DEFAULT_DECAY))
    xp = float(row.get("xp", 0.0))
    trials = float(row.get("trials", 0.0))
    xp_new = xp * (1.0 - decay) + (alpha * float(reward))
    xp_new = _clamp(xp_new, XP_MIN, XP_MAX)
    return {
        "xp": xp_new,
        "trials": trials + 1.0,
        "alpha": alpha,
        "decay": decay,
    }


def update_interaction_gamma_xp(
    *,
    mode: str,
    cause: str,
    reward: float,
    mode_alpha_override: float | None = None,
    mode_decay_override: float | None = None,
    cause_alpha_override: float | None = None,
    cause_decay_override: float | None = None,
    path: Path = DEFAULT_INTERACTION_GAMMA_XP_PATH,
) -> dict[str, Any]:
    state = load_interaction_gamma_xp(path=path)
    mode_key = str(mode or "unknown")
    cause_key = str(cause or "unknown")

    mode_map = state.setdefault("mode", {})
    cause_map = state.setdefault("cause", {})
    mode_row = dict(mode_map.get(mode_key) or _default_row())
    cause_row = dict(cause_map.get(cause_key) or _default_row())

    if mode_alpha_override is not None:
        mode_row["alpha"] = float(mode_alpha_override)
    if mode_decay_override is not None:
        mode_row["decay"] = float(mode_decay_override)
    if cause_alpha_override is not None:
        cause_row["alpha"] = float(cause_alpha_override)
    if cause_decay_override is not None:
        cause_row["decay"] = float(cause_decay_override)

    mode_map[mode_key] = _update_row(mode_row, float(reward))
    cause_map[cause_key] = _update_row(cause_row, float(reward))

    save_interaction_gamma_xp(state, path=path)
    return state


def resolve_interaction_gamma(
    *,
    mode: str,
    cause: str,
    mode_alpha_override: float | None = None,
    mode_decay_override: float | None = None,
    cause_alpha_override: float | None = None,
    cause_decay_override: float | None = None,
    path: Path = DEFAULT_INTERACTION_GAMMA_XP_PATH,
) -> tuple[float, float, float]:
    state = load_interaction_gamma_xp(path=path)
    mode_row = dict((state.get("mode") or {}).get(str(mode or "unknown")) or _default_row())
    cause_row = dict((state.get("cause") or {}).get(str(cause or "unknown")) or _default_row())
    if mode_alpha_override is not None:
        mode_row["alpha"] = float(mode_alpha_override)
    if mode_decay_override is not None:
        mode_row["decay"] = float(mode_decay_override)
    if cause_alpha_override is not None:
        cause_row["alpha"] = float(cause_alpha_override)
    if cause_decay_override is not None:
        cause_row["decay"] = float(cause_decay_override)
    gamma_mode = _clamp(BASE_GAMMA + (float(mode_row.get("xp", 0.0)) * GAMMA_GAIN), GAMMA_MIN, GAMMA_MAX)
    gamma_cause = _clamp(BASE_GAMMA + (float(cause_row.get("xp", 0.0)) * GAMMA_GAIN), GAMMA_MIN, GAMMA_MAX)
    gamma_final = _clamp(gamma_mode + gamma_cause, GAMMA_MIN, GAMMA_MAX)
    return gamma_mode, gamma_cause, gamma_final
