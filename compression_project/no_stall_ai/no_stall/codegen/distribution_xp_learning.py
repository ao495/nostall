from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_distribution_xp(path: str | Path) -> float:
    p = Path(path)
    if not p.exists():
        return 0.0
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0.0
    if isinstance(payload, Mapping):
        xp = _safe_float(payload.get("xp"))
        if xp is not None:
            return float(max(-1.0, min(1.0, xp)))
    return 0.0


def save_distribution_xp(path: str | Path, xp: float) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps({"xp": float(max(-1.0, min(1.0, xp)))}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def compute_distribution_reward(step_success: bool, score_delta: float) -> float:
    """Compute small reward from success and score delta.

    Returns a bounded reward in [-0.02, 0.05].
    """
    base = 0.03 if bool(step_success) else -0.02
    delta_term = 0.4 * float(score_delta)
    reward = base + delta_term
    return max(-0.02, min(0.05, reward))


def update_distribution_xp(previous_xp: float, reward: float, alpha: float = 0.2) -> float:
    prev = float(max(-1.0, min(1.0, previous_xp)))
    a = float(max(0.01, min(0.9, alpha)))
    r = float(max(-0.02, min(0.05, reward)))
    xp = (1.0 - a) * prev + a * r
    return float(max(-1.0, min(1.0, xp)))


def compute_xp_based_distribution_boost(xp: float) -> float:
    """Convert XP to tiny score multiplier boost in [-0.03, +0.05]."""
    x = float(max(-1.0, min(1.0, xp)))
    boost = x * 0.2
    return float(max(-0.03, min(0.05, boost)))

