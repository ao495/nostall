from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_evolution_xp(path: str | Path) -> dict[str, float]:
    p = Path(path)
    if not p.exists():
        return {"xp": 0.0}
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"xp": 0.0}
    if not isinstance(payload, Mapping):
        return {"xp": 0.0}
    return {"xp": float(_safe_float(payload.get("xp")) or 0.0)}


def save_evolution_xp(path: str | Path, state: Mapping[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {"xp": float(_safe_float(state.get("xp")) or 0.0)}
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compute_evolution_reward(
    *,
    success: bool,
    drift: float,
    coherence_state: str,
    self_audit_state: str,
    convergence_index: float,
) -> float:
    reward = 0.02 if bool(success) else -0.02
    reward += 0.01 * (1.0 - _clamp(abs(float(drift)), 0.0, 1.0))
    reward += 0.01 * _clamp(float(convergence_index), 0.0, 1.0)
    if str(coherence_state or "").strip().lower() == "coherent":
        reward += 0.005
    if str(self_audit_state or "").strip() == "Balanced_policy":
        reward += 0.005
    return _clamp(reward, -0.05, 0.05)


def update_evolution_trigger_xp(
    *,
    previous_xp: float,
    reward: float,
    alpha: float = 0.2,
    decay: float = 0.98,
) -> float:
    prev = float(previous_xp)
    rew = float(reward)
    a = _clamp(float(alpha), 0.0, 1.0)
    d = _clamp(float(decay), 0.0, 1.0)
    xp = (prev * d) + (a * rew)
    return _clamp(xp, -1.0, 1.0)


def compute_evolved_trigger(
    *,
    trigger_raw: float,
    xp: float,
    adjustment_scale: float = 0.02,
) -> Mapping[str, float]:
    raw = _clamp(float(trigger_raw), 0.0, 1.0)
    scale = _clamp(float(adjustment_scale), 0.0, 0.1)
    adj = _clamp(float(xp) * scale, -0.03, 0.03)
    final = _clamp(raw + adj, 0.0, 1.0)
    return {
        "evolution_trigger_raw": raw,
        "evolution_trigger_adjustment": adj,
        "evolution_trigger_final": final,
    }


__all__ = [
    "compute_evolution_reward",
    "compute_evolved_trigger",
    "load_evolution_xp",
    "save_evolution_xp",
    "update_evolution_trigger_xp",
]
