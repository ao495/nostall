from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_INSIGHT_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json")
DEFAULT_HISTORY_JSONL = Path("no_stall/reasoning/output/convergence_parallel_civilization_insight_history_v211.jsonl")
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_insight_trend_v211.json")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    except OSError:
        return []
    return rows


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, _to_float(v, 0.0)))


def _slope(vals: List[float]) -> float:
    if len(vals) < 2:
        return 0.0
    return (_to_float(vals[-1], 0.0) - _to_float(vals[0], 0.0)) / float(len(vals) - 1)


def _derive_risks(insight: Dict[str, Any]) -> Dict[str, float]:
    flags = insight.get("flags", []) if isinstance(insight.get("flags"), list) else []
    metrics = insight.get("metrics", {}) if isinstance(insight.get("metrics"), dict) else {}
    status = str(insight.get("status", "healthy"))

    diversity_ratio = _to_float(metrics.get("diversity_ratio", 0.7), 0.7)
    specialization = max(
        _to_float(metrics.get("depth_heavy_ratio", 0.0), 0.0),
        _to_float(metrics.get("reset_heavy_ratio", 0.0), 0.0),
        _to_float(metrics.get("conservative_ratio", 0.0), 0.0),
    )
    pressure = max(
        _to_float(metrics.get("dominance_gap", 0.0), 0.0),
        _to_float(metrics.get("selection_concentration", 0.0), 0.0),
    )

    diversity_risk = _clamp01((0.35 - diversity_ratio) / 0.35) if diversity_ratio < 0.35 else 0.0
    bias_risk = _clamp01((specialization - 0.65) / 0.35) if specialization > 0.65 else 0.0
    pressure_risk = _clamp01((pressure - 0.30) / 0.70) if pressure > 0.30 else 0.0

    if "low_diversity" in flags:
        diversity_risk = max(diversity_risk, 0.8)
    if "over_specialized" in flags:
        bias_risk = max(bias_risk, 0.8)
    if "dominance_risk" in flags or "stagnation_risk" in flags:
        pressure_risk = max(pressure_risk, 0.7)
    if status == "critical":
        diversity_risk = max(diversity_risk, 0.7)
        bias_risk = max(bias_risk, 0.7)
        pressure_risk = max(pressure_risk, 0.7)

    overall_stability = _clamp01(1.0 - (0.40 * diversity_risk + 0.35 * bias_risk + 0.25 * pressure_risk))
    return {
        "diversity_risk": diversity_risk,
        "bias_risk": bias_risk,
        "pressure_risk": pressure_risk,
        "overall_stability": overall_stability,
    }


def build_civilization_insight_trend_v211(
    *,
    insight_json: Path,
    history_jsonl: Path,
    output_json: Path,
    window_days: int = 7,
) -> Path:
    insight = _read_json(insight_json)
    risks = _derive_risks(insight)
    metrics = insight.get("metrics", {}) if isinstance(insight.get("metrics"), dict) else {}
    status = str(insight.get("status", "healthy"))
    flags = insight.get("flags", []) if isinstance(insight.get("flags"), list) else []

    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "flags": [str(x) for x in flags],
        "generation": int(_to_float(metrics.get("generation", 0), 0)),
        "population_size": int(_to_float(metrics.get("population_size", 0), 0)),
        "diversity_ratio": _to_float(metrics.get("diversity_ratio", 0.0), 0.0),
        "dominance_gap": _to_float(metrics.get("dominance_gap", 0.0), 0.0),
        "newborn_ratio": _to_float(metrics.get("newborn_ratio", 0.0), 0.0),
        **risks,
    }
    history_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with history_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

    rows = _read_jsonl(history_jsonl)
    recent = [r for r in rows if isinstance(r, dict)][-max(2, int(window_days)) :]
    labels: List[str] = []
    diversity: List[float] = []
    bias: List[float] = []
    pressure: List[float] = []
    stability: List[float] = []
    statuses: List[str] = []
    for r in recent:
        ts = str(r.get("timestamp", ""))
        labels.append(ts[5:10] if len(ts) >= 10 else ts)
        diversity.append(_to_float(r.get("diversity_risk", 0.0), 0.0))
        bias.append(_to_float(r.get("bias_risk", 0.0), 0.0))
        pressure.append(_to_float(r.get("pressure_risk", 0.0), 0.0))
        stability.append(_to_float(r.get("overall_stability", 0.0), 0.0))
        statuses.append(str(r.get("status", "healthy")))

    slope_div = _slope(diversity)
    slope_bias = _slope(bias)
    slope_pressure = _slope(pressure)
    slope_stability = _slope(stability)

    trend_flags: List[str] = []
    if slope_div > 0.05 or slope_bias > 0.05 or slope_pressure > 0.05:
        trend_flags.append("risk_up")
    if slope_stability < -0.05:
        trend_flags.append("stability_down")
    if slope_div <= 0.0 and slope_bias <= 0.0 and slope_pressure <= 0.0 and slope_stability >= 0.02:
        trend_flags.append("stabilizing")
    if (max(diversity[-3:] or [0.0]) >= 0.7 and min(stability[-3:] or [1.0]) <= 0.5):
        trend_flags.append("divergence")

    def _avg(vals: List[float]) -> float:
        return sum(vals) / float(len(vals)) if vals else 0.0

    collapse_risk = _clamp01(
        0.45 * max(0.0, -slope_stability) / 0.08
        + 0.25 * max(0.0, slope_div) / 0.08
        + 0.20 * max(0.0, slope_bias) / 0.08
        + 0.10 * max(0.0, slope_pressure) / 0.08
    )
    if "divergence" in trend_flags:
        collapse_risk = max(collapse_risk, 0.8)
    elif "risk_up" in trend_flags and "stability_down" in trend_flags:
        collapse_risk = max(collapse_risk, 0.65)

    if collapse_risk >= 0.8:
        mode = "safe"
    else:
        mode = "normal"
    depth_limit = 1 if collapse_risk >= 0.6 else 2
    reset_boost = _clamp01(0.20 + 0.70 * collapse_risk)
    if slope_bias > 0.03:
        branch_bias = "conservative"
    elif slope_div > 0.03:
        branch_bias = "exploratory"
    else:
        branch_bias = "balanced"

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v2.1.2",
        "window_days": int(max(2, int(window_days))),
        "sample_count": len(recent),
        "latest": {
            "status": statuses[-1] if statuses else "healthy",
            "diversity_risk": diversity[-1] if diversity else 0.0,
            "bias_risk": bias[-1] if bias else 0.0,
            "pressure_risk": pressure[-1] if pressure else 0.0,
            "overall_stability": stability[-1] if stability else 1.0,
        },
        "avg_7d": {
            "diversity_risk": _avg(diversity),
            "bias_risk": _avg(bias),
            "pressure_risk": _avg(pressure),
            "overall_stability": _avg(stability),
        },
        "slopes_7d": {
            "diversity_risk": slope_div,
            "bias_risk": slope_bias,
            "pressure_risk": slope_pressure,
            "overall_stability": slope_stability,
        },
        "collapse_risk": collapse_risk,
        "trend_flags": trend_flags,
        "trend_adjustments": {
            "mode": mode,
            "depth_limit": depth_limit,
            "reset_boost": reset_boost,
            "branch_bias": branch_bias,
        },
        "trend": {
            "labels": labels,
            "diversity_risk": diversity,
            "bias_risk": bias,
            "pressure_risk": pressure,
            "overall_stability": stability,
            "status": statuses,
        },
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build civilization insight trend (v2.1.2).")
    p.add_argument("--insight-json", default=str(DEFAULT_INSIGHT_JSON))
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_JSONL))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    p.add_argument("--window-days", type=int, default=7)
    args = p.parse_args()

    out = build_civilization_insight_trend_v211(
        insight_json=Path(args.insight_json),
        history_jsonl=Path(args.history_jsonl),
        output_json=Path(args.output_json),
        window_days=max(2, int(args.window_days)),
    )
    print(f"convergence_parallel_insight_trend_json={out}")


if __name__ == "__main__":
    main()
