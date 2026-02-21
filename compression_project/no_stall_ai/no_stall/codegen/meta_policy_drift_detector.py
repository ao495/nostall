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


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _l2_distance(a: list[float], b: list[float]) -> float:
    dim = min(len(a), len(b))
    if dim <= 0:
        return 0.0
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(dim)))


def compute_meta_policy_drift(vector_history: list[list[float]], window: int = 20) -> dict[str, Any]:
    vectors = [v for v in vector_history if isinstance(v, list) and v]
    if not vectors:
        return {
            "avg_drift": 0.0,
            "max_drift": 0.0,
            "drift_accel": 0.0,
            "variance": 0.0,
            "series": [],
        }
    use = vectors[-max(2, int(window)) :]
    drifts: list[float] = []
    for i in range(1, len(use)):
        left = [float(x) for x in use[i - 1] if _safe_float(x) is not None]
        right = [float(x) for x in use[i] if _safe_float(x) is not None]
        drifts.append(_l2_distance(left, right))

    if not drifts:
        return {
            "avg_drift": 0.0,
            "max_drift": 0.0,
            "drift_accel": 0.0,
            "variance": 0.0,
            "series": [],
        }

    avg_drift = sum(drifts) / len(drifts)
    max_drift = max(drifts)
    variance = sum((d - avg_drift) ** 2 for d in drifts) / len(drifts)
    if len(drifts) >= 2:
        accel_series = [drifts[i] - drifts[i - 1] for i in range(1, len(drifts))]
        drift_accel = sum(accel_series) / len(accel_series)
    else:
        drift_accel = 0.0
    return {
        "avg_drift": float(avg_drift),
        "max_drift": float(max_drift),
        "drift_accel": float(drift_accel),
        "variance": float(variance),
        "series": drifts[-20:],
    }


def classify_meta_policy_regime(avg_drift: float, drift_accel: float) -> str:
    if avg_drift > 0.08 or drift_accel > 0.03:
        return "Unstable"
    if avg_drift < 0.03 and drift_accel < 0.01:
        return "Stable"
    return "Adaptive"


def compute_meta_policy_stability_score(
    avg_drift: float,
    drift_accel: float,
    variance: float,
) -> float:
    risk = (0.5 * float(avg_drift)) + (0.3 * float(drift_accel)) + (0.2 * float(variance))
    return _clamp01(1.0 - _clamp01(risk))


def load_recent_meta_policy_vectors(
    log_root: str | Path = "nostall_os/parallel_logs",
    max_items: int = 80,
) -> list[list[float]]:
    root = Path(log_root)
    if not root.exists():
        return []
    files = sorted(root.glob("step_logic_metrics_*.jsonl"))
    vectors: list[list[float]] = []
    for path in files:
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
            raw = obj.get("meta_policy_vector")
            if not isinstance(raw, list):
                continue
            vec = [float(v) for v in raw if _safe_float(v) is not None]
            if vec:
                vectors.append(vec)
    return vectors[-max_items:]

