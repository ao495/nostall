from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


DEFAULT_INTERACTION_GAMMA_REWARD_META_PATH = Path("nostall_os/state/interaction_gamma_reward_meta.json")

DEFAULT_ALPHA = 0.06
DEFAULT_DECAY = 0.02
GAIN_SCALE = 0.18

BASE_SUCCESS = 0.5
BASE_FAILURE = -0.4
BASE_DRIFT = 0.2
BASE_VIOLATION = -0.3


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _default_row() -> dict[str, float]:
    return {
        "reward_gain_success": BASE_SUCCESS,
        "reward_gain_failure": BASE_FAILURE,
        "reward_gain_drift": BASE_DRIFT,
        "reward_gain_violation": BASE_VIOLATION,
        "xp_success": 0.0,
        "xp_failure": 0.0,
        "xp_drift": 0.0,
        "xp_violation": 0.0,
        "alpha": DEFAULT_ALPHA,
        "decay": DEFAULT_DECAY,
        "alpha_success": DEFAULT_ALPHA,
        "decay_success": DEFAULT_DECAY,
        "alpha_failure": DEFAULT_ALPHA,
        "decay_failure": DEFAULT_DECAY,
        "alpha_drift": DEFAULT_ALPHA,
        "decay_drift": DEFAULT_DECAY,
        "alpha_violation": DEFAULT_ALPHA,
        "decay_violation": DEFAULT_DECAY,
        "count": 0.0,
    }


def _default_state() -> dict[str, Any]:
    return {"mode": {}, "cause": {}}


def load_interaction_gamma_reward_meta(
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_META_PATH,
) -> dict[str, Any]:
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


def save_interaction_gamma_reward_meta(
    state: Mapping[str, Any],
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_META_PATH,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_row(
    row: Mapping[str, Any],
    *,
    reward_success: float,
    reward_failure: float,
    reward_drift: float,
    reward_violation: float,
    alpha_success_override: float | None = None,
    decay_success_override: float | None = None,
    alpha_failure_override: float | None = None,
    decay_failure_override: float | None = None,
    alpha_drift_override: float | None = None,
    decay_drift_override: float | None = None,
    alpha_violation_override: float | None = None,
    decay_violation_override: float | None = None,
) -> dict[str, float]:
    alpha_success = float(row.get("alpha_success", row.get("alpha", DEFAULT_ALPHA)))
    decay_success = float(row.get("decay_success", row.get("decay", DEFAULT_DECAY)))
    alpha_failure = float(row.get("alpha_failure", row.get("alpha", DEFAULT_ALPHA)))
    decay_failure = float(row.get("decay_failure", row.get("decay", DEFAULT_DECAY)))
    alpha_drift = float(row.get("alpha_drift", row.get("alpha", DEFAULT_ALPHA)))
    decay_drift = float(row.get("decay_drift", row.get("decay", DEFAULT_DECAY)))
    alpha_violation = float(row.get("alpha_violation", row.get("alpha", DEFAULT_ALPHA)))
    decay_violation = float(row.get("decay_violation", row.get("decay", DEFAULT_DECAY)))

    if alpha_success_override is not None:
        alpha_success = float(alpha_success_override)
    if decay_success_override is not None:
        decay_success = float(decay_success_override)
    if alpha_failure_override is not None:
        alpha_failure = float(alpha_failure_override)
    if decay_failure_override is not None:
        decay_failure = float(decay_failure_override)
    if alpha_drift_override is not None:
        alpha_drift = float(alpha_drift_override)
    if decay_drift_override is not None:
        decay_drift = float(decay_drift_override)
    if alpha_violation_override is not None:
        alpha_violation = float(alpha_violation_override)
    if decay_violation_override is not None:
        decay_violation = float(decay_violation_override)

    xp_success = (float(row.get("xp_success", 0.0)) * (1.0 - decay_success)) + (
        alpha_success * float(reward_success)
    )
    xp_failure = (float(row.get("xp_failure", 0.0)) * (1.0 - decay_failure)) + (
        alpha_failure * float(reward_failure)
    )
    xp_drift = (float(row.get("xp_drift", 0.0)) * (1.0 - decay_drift)) + (
        alpha_drift * float(reward_drift)
    )
    xp_violation = (float(row.get("xp_violation", 0.0)) * (1.0 - decay_violation)) + (
        alpha_violation * float(reward_violation)
    )
    return {
        "reward_gain_success": _clamp(BASE_SUCCESS + (xp_success * GAIN_SCALE), 0.0, 1.0),
        "reward_gain_failure": _clamp(BASE_FAILURE + (xp_failure * GAIN_SCALE), -1.0, 0.0),
        "reward_gain_drift": _clamp(BASE_DRIFT + (xp_drift * GAIN_SCALE), 0.0, 1.0),
        "reward_gain_violation": _clamp(BASE_VIOLATION + (xp_violation * GAIN_SCALE), -1.0, 0.0),
        "xp_success": xp_success,
        "xp_failure": xp_failure,
        "xp_drift": xp_drift,
        "xp_violation": xp_violation,
        "alpha": float(row.get("alpha", DEFAULT_ALPHA)),
        "decay": float(row.get("decay", DEFAULT_DECAY)),
        "alpha_success": alpha_success,
        "decay_success": decay_success,
        "alpha_failure": alpha_failure,
        "decay_failure": decay_failure,
        "alpha_drift": alpha_drift,
        "decay_drift": decay_drift,
        "alpha_violation": alpha_violation,
        "decay_violation": decay_violation,
        "count": float(row.get("count", 0.0)) + 1.0,
    }


def update_interaction_gamma_reward_meta(
    *,
    mode: str,
    cause: str,
    reward_success: float,
    reward_failure: float,
    reward_drift: float,
    reward_violation: float,
    alpha_success_override: float | None = None,
    decay_success_override: float | None = None,
    alpha_failure_override: float | None = None,
    decay_failure_override: float | None = None,
    alpha_drift_override: float | None = None,
    decay_drift_override: float | None = None,
    alpha_violation_override: float | None = None,
    decay_violation_override: float | None = None,
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_META_PATH,
) -> dict[str, Any]:
    state = load_interaction_gamma_reward_meta(path=path)
    mode_key = str(mode or "unknown")
    cause_key = str(cause or "unknown")
    mode_map = state.setdefault("mode", {})
    cause_map = state.setdefault("cause", {})
    mode_row = dict(mode_map.get(mode_key) or _default_row())
    cause_row = dict(cause_map.get(cause_key) or _default_row())
    mode_map[mode_key] = _update_row(
        mode_row,
        reward_success=reward_success,
        reward_failure=reward_failure,
        reward_drift=reward_drift,
        reward_violation=reward_violation,
        alpha_success_override=alpha_success_override,
        decay_success_override=decay_success_override,
        alpha_failure_override=alpha_failure_override,
        decay_failure_override=decay_failure_override,
        alpha_drift_override=alpha_drift_override,
        decay_drift_override=decay_drift_override,
        alpha_violation_override=alpha_violation_override,
        decay_violation_override=decay_violation_override,
    )
    cause_map[cause_key] = _update_row(
        cause_row,
        reward_success=reward_success,
        reward_failure=reward_failure,
        reward_drift=reward_drift,
        reward_violation=reward_violation,
        alpha_success_override=alpha_success_override,
        decay_success_override=decay_success_override,
        alpha_failure_override=alpha_failure_override,
        decay_failure_override=decay_failure_override,
        alpha_drift_override=alpha_drift_override,
        decay_drift_override=decay_drift_override,
        alpha_violation_override=alpha_violation_override,
        decay_violation_override=decay_violation_override,
    )
    save_interaction_gamma_reward_meta(state, path=path)
    return state


def resolve_interaction_gamma_reward_gains(
    *,
    mode: str,
    cause: str,
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_META_PATH,
) -> tuple[float, float, float, float]:
    state = load_interaction_gamma_reward_meta(path=path)
    mode_row = ((state.get("mode") or {}).get(str(mode or "unknown")) or _default_row())
    cause_row = ((state.get("cause") or {}).get(str(cause or "unknown")) or _default_row())

    g_success = (float(mode_row.get("reward_gain_success", BASE_SUCCESS)) + float(cause_row.get("reward_gain_success", BASE_SUCCESS))) / 2.0
    g_failure = (float(mode_row.get("reward_gain_failure", BASE_FAILURE)) + float(cause_row.get("reward_gain_failure", BASE_FAILURE))) / 2.0
    g_drift = (float(mode_row.get("reward_gain_drift", BASE_DRIFT)) + float(cause_row.get("reward_gain_drift", BASE_DRIFT))) / 2.0
    g_violation = (float(mode_row.get("reward_gain_violation", BASE_VIOLATION)) + float(cause_row.get("reward_gain_violation", BASE_VIOLATION))) / 2.0
    return (
        _clamp(g_success, 0.0, 1.0),
        _clamp(g_failure, -1.0, 0.0),
        _clamp(g_drift, 0.0, 1.0),
        _clamp(g_violation, -1.0, 0.0),
    )
