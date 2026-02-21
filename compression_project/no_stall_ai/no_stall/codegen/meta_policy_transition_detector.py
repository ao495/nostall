from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _strength_regime_shift(from_regime: str, to_regime: str) -> float:
    order = {"Stable": 0, "Adaptive": 1, "Unstable": 2}
    if from_regime not in order or to_regime not in order:
        return 0.2
    return min(1.0, 0.2 + (0.3 * abs(order[to_regime] - order[from_regime])))


def detect_meta_policy_transitions(
    history: list[Mapping[str, Any]],
    window: int = 30,
) -> dict[str, Any]:
    rows = [r for r in history if isinstance(r, Mapping)][-max(3, int(window)) :]
    if len(rows) < 3:
        return {"transition_points": []}

    drifts: list[float] = []
    for r in rows:
        d = r.get("meta_policy_drift")
        if isinstance(d, Mapping):
            drifts.append(float(_safe_float(d.get("avg_drift")) or 0.0))
        else:
            drifts.append(0.0)

    avg_recent = sum(drifts) / len(drifts) if drifts else 0.0
    points: list[dict[str, Any]] = []
    for i in range(1, len(rows)):
        prev = rows[i - 1]
        cur = rows[i]
        prev_regime = str(prev.get("meta_policy_regime") or "")
        cur_regime = str(cur.get("meta_policy_regime") or "")
        cur_stability = float(_safe_float(cur.get("meta_policy_stability_score")) or 0.0)
        prev_stability = float(_safe_float(prev.get("meta_policy_stability_score")) or cur_stability)
        cur_drift = drifts[i] if i < len(drifts) else 0.0

        reasons: list[dict[str, Any]] = []
        if prev_regime and cur_regime and prev_regime != cur_regime:
            reasons.append(
                {
                    "type": "regime_shift",
                    "from": prev_regime,
                    "to": cur_regime,
                    "strength": _strength_regime_shift(prev_regime, cur_regime),
                }
            )
        if cur_drift > max(0.03, avg_recent * 1.6):
            reasons.append(
                {
                    "type": "drift_spike",
                    "delta": float(cur_drift - avg_recent),
                }
            )
        drop = prev_stability - cur_stability
        if prev_stability > 0 and drop / max(1e-9, prev_stability) >= 0.30:
            reasons.append(
                {
                    "type": "stability_crash",
                    "drop": float(drop / max(1e-9, prev_stability)),
                }
            )
        if reasons:
            base_strength = 0.0
            for rs in reasons:
                if rs.get("type") == "regime_shift":
                    base_strength += float(rs.get("strength") or 0.0)
                elif rs.get("type") == "drift_spike":
                    base_strength += min(1.0, abs(float(rs.get("delta") or 0.0)) * 10.0)
                elif rs.get("type") == "stability_crash":
                    base_strength += min(1.0, abs(float(rs.get("drop") or 0.0)))
            points.append(
                {
                    "t": i,
                    "timestamp": str(cur.get("timestamp") or ""),
                    "reasons": reasons,
                    "strength": min(1.0, base_strength / max(1, len(reasons))),
                }
            )
    return {"transition_points": points}


def classify_transition_phase(
    avg_drift: float,
    stability_score: float,
    meta_policy_regime: str,
) -> str:
    regime = str(meta_policy_regime or "")
    if avg_drift < 0.03 and stability_score > 0.70 and regime == "Stable":
        return "Converging"
    if avg_drift > 0.08 or stability_score < 0.45 or regime == "Unstable":
        return "Turbulent"
    return "Adaptive Expansion"


def summarize_transition_intensity(
    transition_points: list[Mapping[str, Any]],
    phases: list[str] | None = None,
    window: int = 30,
) -> dict[str, Any]:
    points = [p for p in transition_points if isinstance(p, Mapping)][-max(1, int(window)) :]
    strengths = [float(_safe_float(p.get("strength")) or 0.0) for p in points]
    phase_hist: dict[str, int] = {}
    for ph in phases or []:
        k = str(ph or "")
        if k:
            phase_hist[k] = phase_hist.get(k, 0) + 1
    return {
        "transition_rate": (len(points) / max(1, int(window))),
        "avg_transition_strength": (sum(strengths) / len(strengths)) if strengths else 0.0,
        "phase_histogram": phase_hist,
    }


def load_recent_meta_policy_history(
    log_root: str | Path = "nostall_os/parallel_logs",
    max_items: int = 120,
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
                    "meta_policy_drift": (
                        dict(obj.get("meta_policy_drift"))
                        if isinstance(obj.get("meta_policy_drift"), Mapping)
                        else {}
                    ),
                    "meta_policy_regime": str(obj.get("meta_policy_regime") or ""),
                    "meta_policy_stability_score": _safe_float(obj.get("meta_policy_stability_score")),
                }
            )
    return rows[-max_items:]

