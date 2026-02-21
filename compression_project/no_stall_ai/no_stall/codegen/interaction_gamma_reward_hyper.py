from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


DEFAULT_INTERACTION_GAMMA_REWARD_HYPER_PATH = Path("nostall_os/state/interaction_gamma_reward_hyper.json")

TERMS = ("success", "failure", "drift", "violation")
BASE_ALPHA = 0.06
BASE_DECAY = 0.02
HYPER_ALPHA = 0.05
HYPER_DECAY = 0.02
GAIN_ALPHA = 0.12
GAIN_DECAY = 0.08
ALPHA_MIN = 0.01
ALPHA_MAX = 0.25
DECAY_MIN = 0.00
DECAY_MAX = 0.15


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _default_row() -> dict[str, float]:
    row: dict[str, float] = {"count": 0.0}
    for term in TERMS:
        row[f"alpha_{term}"] = BASE_ALPHA
        row[f"decay_{term}"] = BASE_DECAY
        row[f"xp_alpha_{term}"] = 0.0
        row[f"xp_decay_{term}"] = 0.0
    return row


def _default_state() -> dict[str, Any]:
    return {"mode": {}, "cause": {}}


def load_interaction_gamma_reward_hyper(
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_HYPER_PATH,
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


def save_interaction_gamma_reward_hyper(
    state: Mapping[str, Any],
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_HYPER_PATH,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _update_row(row: Mapping[str, Any], reward_terms: Mapping[str, float]) -> dict[str, float]:
    out = dict(_default_row())
    out.update({k: float(v) for k, v in dict(row).items() if isinstance(v, (int, float))})
    for term in TERMS:
        signal = float(reward_terms.get(term, 0.0))
        xp_a_key = f"xp_alpha_{term}"
        xp_d_key = f"xp_decay_{term}"
        a_key = f"alpha_{term}"
        d_key = f"decay_{term}"
        xp_alpha_old = float(out.get(xp_a_key, 0.0))
        xp_decay_old = float(out.get(xp_d_key, 0.0))
        xp_alpha_new = (xp_alpha_old * (1.0 - HYPER_DECAY)) + (HYPER_ALPHA * signal)
        xp_decay_new = (xp_decay_old * (1.0 - HYPER_DECAY)) + (HYPER_ALPHA * (-signal))
        out[xp_a_key] = xp_alpha_new
        out[xp_d_key] = xp_decay_new
        out[a_key] = _clamp(BASE_ALPHA + (xp_alpha_new * GAIN_ALPHA), ALPHA_MIN, ALPHA_MAX)
        out[d_key] = _clamp(BASE_DECAY + (xp_decay_new * GAIN_DECAY), DECAY_MIN, DECAY_MAX)
    out["count"] = float(out.get("count", 0.0)) + 1.0
    return out


def update_interaction_gamma_reward_hyper(
    *,
    mode: str,
    cause: str,
    reward_terms: Mapping[str, float],
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_HYPER_PATH,
) -> dict[str, Any]:
    state = load_interaction_gamma_reward_hyper(path=path)
    mode_key = str(mode or "unknown")
    cause_key = str(cause or "unknown")
    mode_map = state.setdefault("mode", {})
    cause_map = state.setdefault("cause", {})
    mode_row = dict(mode_map.get(mode_key) or _default_row())
    cause_row = dict(cause_map.get(cause_key) or _default_row())
    mode_map[mode_key] = _update_row(mode_row, reward_terms=reward_terms)
    cause_map[cause_key] = _update_row(cause_row, reward_terms=reward_terms)
    save_interaction_gamma_reward_hyper(state, path=path)
    return state


def resolve_interaction_gamma_reward_hyper(
    *,
    mode: str,
    cause: str,
    path: Path = DEFAULT_INTERACTION_GAMMA_REWARD_HYPER_PATH,
) -> dict[str, float]:
    state = load_interaction_gamma_reward_hyper(path=path)
    mode_row = ((state.get("mode") or {}).get(str(mode or "unknown")) or _default_row())
    cause_row = ((state.get("cause") or {}).get(str(cause or "unknown")) or _default_row())
    out: dict[str, float] = {}
    for term in TERMS:
        a_key = f"alpha_{term}"
        d_key = f"decay_{term}"
        a = (float(mode_row.get(a_key, BASE_ALPHA)) + float(cause_row.get(a_key, BASE_ALPHA))) / 2.0
        d = (float(mode_row.get(d_key, BASE_DECAY)) + float(cause_row.get(d_key, BASE_DECAY))) / 2.0
        out[a_key] = _clamp(a, ALPHA_MIN, ALPHA_MAX)
        out[d_key] = _clamp(d, DECAY_MIN, DECAY_MAX)
    return out
