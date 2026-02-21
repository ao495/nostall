from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json
import math


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _sigmoid(x: float) -> float:
    # Clamp to avoid overflow while keeping monotonicity.
    x = max(-12.0, min(12.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def load_recent_propagation_history(
    log_root: str | Path = "nostall_os/parallel_logs",
    max_items: int = 80,
) -> list[dict[str, float]]:
    root = Path(log_root)
    if not root.exists():
        return []
    files = sorted(root.rglob("step_logic_metrics_*.jsonl"))
    rows: list[dict[str, float]] = []
    for path in files[-10:]:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            text = line.strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, Mapping):
                continue
            pb = _safe_float(obj.get("fusion_propagation_bias"))
            if pb is None:
                continue
            rows.append({"fusion_propagation_bias": float(pb)})
    return rows[-max_items:]


def compute_temporal_distribution(
    history: list[Mapping[str, Any]],
    window: int = 20,
) -> dict[str, float]:
    biases = []
    for row in history[-max(4, window):]:
        v = _safe_float(row.get("fusion_propagation_bias"))
        if v is not None:
            biases.append(float(v))
    # Keep v0.2 behavior when history is still sparse.
    if len(biases) < 4:
        return {"temporal_weight": 1.0}

    half = max(1, len(biases) // 2)
    past = biases[:half]
    recent = biases[half:]
    past_avg = sum(past) / max(1, len(past))
    recent_avg = sum(recent) / max(1, len(recent))
    trend = recent_avg - past_avg
    temporal_weight = _sigmoid(trend * 80.0)
    temporal_weight = max(0.0, min(1.0, temporal_weight))
    return {"temporal_weight": temporal_weight}


def combine_distribution(
    base: Mapping[str, Any],
    temporal_factor: float | int | None,
) -> dict[str, float]:
    tf = _safe_float(temporal_factor)
    if tf is None:
        tf = 1.0
    tf = max(0.0, min(1.0, float(tf)))
    scale = 0.5 + (0.5 * tf)

    mini = _safe_float(base.get("mini_policy_bias")) or 0.0
    step = _safe_float(base.get("step_policy_bias")) or 0.0
    mode = _safe_float(base.get("mode_bias")) or 0.0
    return {
        "mini_policy_bias": mini * scale,
        "step_policy_bias": step * scale,
        "mode_bias": mode * scale,
        "temporal_weight": tf,
    }

