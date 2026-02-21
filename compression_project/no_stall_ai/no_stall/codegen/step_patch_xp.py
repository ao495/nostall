from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Mapping
import json


DEFAULT_XP_PATH = Path("nostall_os/state/step_patch_strategy_xp.json")
DEFAULT_ALPHA = 0.15
DEFAULT_DECAY = 0.98


def _norm_alpha(value: Any) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return DEFAULT_ALPHA
    return min(1.0, max(0.01, v))


def _norm_decay(value: Any) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return DEFAULT_DECAY
    return min(1.0, max(0.80, v))


def _default_row() -> Dict[str, float]:
    return {
        "success": 0.0,
        "fail": 0.0,
        "wins": 0.0,
        "losses": 0.0,
        "alpha": DEFAULT_ALPHA,
        "decay": DEFAULT_DECAY,
    }


def default_xp_state(strategies: Iterable[str]) -> Dict[str, Dict[str, float]]:
    return {str(s): _default_row() for s in strategies if str(s)}


def load_xp_state(
    path: Path = DEFAULT_XP_PATH,
    strategies: Iterable[str] | None = None,
) -> Dict[str, Dict[str, float]]:
    base = default_xp_state(strategies or [])
    if not path.exists():
        return base
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return base
    if not isinstance(payload, Mapping):
        return base

    out = dict(base)
    for key, value in payload.items():
        if not isinstance(value, Mapping):
            continue
        success = float(value.get("success", value.get("wins", 0)) or 0.0)
        fail = float(value.get("fail", value.get("losses", 0)) or 0.0)
        wins = float(value.get("wins", success) or 0.0)
        losses = float(value.get("losses", fail) or 0.0)
        alpha = _norm_alpha(value.get("alpha", DEFAULT_ALPHA))
        decay = _norm_decay(value.get("decay", DEFAULT_DECAY))
        out[str(key)] = {
            "success": max(0.0, success),
            "fail": max(0.0, fail),
            "wins": max(0.0, wins),
            "losses": max(0.0, losses),
            "alpha": alpha,
            "decay": decay,
        }
    return out


def save_xp_state(state: Mapping[str, Mapping[str, Any]], path: Path = DEFAULT_XP_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized: Dict[str, Dict[str, float]] = {}
    for key, value in state.items():
        if not isinstance(value, Mapping):
            continue
        success = max(0.0, float(value.get("success", value.get("wins", 0.0)) or 0.0))
        fail = max(0.0, float(value.get("fail", value.get("losses", 0.0)) or 0.0))
        wins = max(0.0, float(value.get("wins", success) or 0.0))
        losses = max(0.0, float(value.get("losses", fail) or 0.0))
        normalized[str(key)] = {
            "success": success,
            "fail": fail,
            "wins": wins,
            "losses": losses,
            "alpha": _norm_alpha(value.get("alpha", DEFAULT_ALPHA)),
            "decay": _norm_decay(value.get("decay", DEFAULT_DECAY)),
        }
    path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_xp_state(
    *,
    strategy: str,
    success: bool,
    path: Path = DEFAULT_XP_PATH,
    strategies: Iterable[str] | None = None,
) -> Dict[str, Dict[str, float]]:
    strategy_key = str(strategy or "").strip()
    if not strategy_key:
        return load_xp_state(path=path, strategies=strategies or [])
    state = load_xp_state(path=path, strategies=strategies or [])
    row = state.setdefault(strategy_key, _default_row())
    decay = _norm_decay(row.get("decay", DEFAULT_DECAY))
    alpha = _norm_alpha(row.get("alpha", DEFAULT_ALPHA))
    # Exponential forgetting keeps the policy adaptive.
    row["success"] = max(0.0, float(row.get("success", 0.0) or 0.0) * decay)
    row["fail"] = max(0.0, float(row.get("fail", 0.0) or 0.0) * decay)
    row["wins"] = max(0.0, float(row.get("wins", 0.0) or 0.0) * decay)
    row["losses"] = max(0.0, float(row.get("losses", 0.0) or 0.0) * decay)
    if success:
        row["success"] = float(row.get("success", 0.0)) + alpha
        row["wins"] = float(row.get("wins", 0.0)) + alpha
    else:
        row["fail"] = float(row.get("fail", 0.0)) + alpha
        row["losses"] = float(row.get("losses", 0.0)) + alpha
    row["alpha"] = alpha
    row["decay"] = decay
    save_xp_state(state, path=path)
    return state


def success_rate(row: Mapping[str, Any]) -> float:
    success = float(row.get("success", row.get("wins", 0)) or 0)
    fail = float(row.get("fail", row.get("losses", 0)) or 0)
    total = success + fail
    if total <= 0:
        return 0.0
    return success / total
