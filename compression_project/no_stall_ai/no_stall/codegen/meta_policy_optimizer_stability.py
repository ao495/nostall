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


def smooth_value(prev: float | None, new: float, alpha: float = 0.25) -> float:
    a = _clamp(float(alpha), 0.0, 1.0)
    if prev is None:
        return float(new)
    return (a * float(new)) + ((1.0 - a) * float(prev))


def smooth_series(history: list[float], alpha: float = 0.25) -> list[float]:
    out: list[float] = []
    prev: float | None = None
    for v in history:
        prev = smooth_value(prev, float(v), alpha=alpha)
        out.append(prev)
    return out


def compute_effective_lr(base_lr: float, drift_sigma: float) -> float:
    base = _clamp(float(base_lr), 0.0, 1.0)
    sigma = _clamp(float(drift_sigma), 0.0, 1.0)
    return _clamp(base * (1.0 - sigma), 0.0, 1.0)


def apply_coherence_anchor(
    param: float,
    stable_mean: float,
    coherence_state: str,
    self_audit_state: str,
    anchor_lambda: float = 0.05,
) -> tuple[float, float]:
    p = float(param)
    target = float(stable_mean)
    if str(coherence_state) != "coherent" or str(self_audit_state) != "Balanced_policy":
        return p, 0.0
    lam = _clamp(float(anchor_lambda), 0.0, 1.0)
    corrected = p - (lam * (p - target))
    magnitude = abs(corrected - p)
    return corrected, magnitude


def _classify_optimizer_stability(global_stability: float, drift_sigma: float) -> str:
    if global_stability >= 0.75 and drift_sigma <= 0.25:
        return "Stable"
    if global_stability <= 0.50 or drift_sigma >= 0.50:
        return "High-drift"
    return "Mild-drift"


def compute_optimizer_stability_metrics(
    history: list[Mapping[str, Any]],
    *,
    grad_norm: float,
    update_norm: float,
    param_norm: float,
    mode_bias_v09: float,
    score_after_v09: float,
    base_lr: float,
    global_stability: float,
    alpha: float = 0.25,
    window: int = 16,
) -> dict[str, float | str]:
    tail = [h for h in history if isinstance(h, Mapping)][-max(1, int(window) - 1) :]

    grad_hist = [float(_safe_float(h.get("meta_policy_optimizer_loss")) or 0.0) for h in tail]
    upd_hist = [float(_safe_float(h.get("meta_policy_optimizer_update_norm")) or 0.0) for h in tail]
    prm_hist = [float(_safe_float(h.get("meta_policy_optimizer_param_norm")) or 0.0) for h in tail]
    bias_hist = [float(_safe_float(h.get("meta_policy_mode_bias_v0_9")) or 0.0) for h in tail]
    score_hist = [float(_safe_float(h.get("score_after_meta_policy_v0_9")) or 0.0) for h in tail]

    grad_series = smooth_series(grad_hist + [float(grad_norm)], alpha=alpha)
    upd_series = smooth_series(upd_hist + [float(update_norm)], alpha=alpha)
    prm_series = smooth_series(prm_hist + [float(param_norm)], alpha=alpha)
    bias_series = smooth_series(bias_hist + [float(mode_bias_v09)], alpha=alpha)
    score_series = smooth_series(score_hist + [float(score_after_v09)], alpha=alpha)

    drift_sigma = _clamp(1.0 - float(global_stability), 0.0, 1.0)
    effective_lr = compute_effective_lr(base_lr, drift_sigma)
    state = _classify_optimizer_stability(float(global_stability), drift_sigma)
    return {
        "smoothed_grad_norm": float(grad_series[-1]) if grad_series else float(grad_norm),
        "smoothed_update_norm": float(upd_series[-1]) if upd_series else float(update_norm),
        "smoothed_param_norm": float(prm_series[-1]) if prm_series else float(param_norm),
        "smoothed_mode_bias_v0_9": float(bias_series[-1]) if bias_series else float(mode_bias_v09),
        "smoothed_score_after_v0_9": float(score_series[-1]) if score_series else float(score_after_v09),
        "effective_lr": float(effective_lr),
        "optimizer_stability_state": state,
    }


def load_recent_optimizer_history(
    log_root: str | Path = "nostall_os/parallel_logs",
    max_items: int = 16,
) -> list[dict[str, Any]]:
    root = Path(log_root)
    if not root.exists():
        return []
    files = sorted(root.glob("step_logic_metrics_*.jsonl"))
    rows: list[dict[str, Any]] = []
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
            rows.append(
                {
                    "timestamp": str(obj.get("timestamp") or ""),
                    "meta_policy_optimizer_loss": _safe_float(obj.get("meta_policy_optimizer_loss")),
                    "meta_policy_optimizer_update_norm": _safe_float(
                        obj.get("meta_policy_optimizer_update_norm")
                    ),
                    "meta_policy_optimizer_param_norm": _safe_float(
                        obj.get("meta_policy_optimizer_param_norm")
                    ),
                    "meta_policy_mode_bias_v0_9": _safe_float(obj.get("meta_policy_mode_bias_v0_9")),
                    "score_after_meta_policy_v0_9": _safe_float(obj.get("score_after_meta_policy_v0_9")),
                    "score_after_optimizer_v1_1": _safe_float(obj.get("score_after_optimizer_v1_1")),
                    "optimizer_stability_state": str(obj.get("optimizer_stability_state") or ""),
                }
            )
    return rows[-max(1, int(max_items)) :]


__all__ = [
    "apply_coherence_anchor",
    "compute_effective_lr",
    "compute_optimizer_stability_metrics",
    "load_recent_optimizer_history",
    "smooth_series",
    "smooth_value",
]
