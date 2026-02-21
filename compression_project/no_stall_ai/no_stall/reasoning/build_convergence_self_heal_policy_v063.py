from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_HISTORY_JSONL = Path("no_stall/reasoning/output/heal_outcome_history_v063.jsonl")
DEFAULT_CIVILIZATION_INSIGHT_JSON = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json"
)
DEFAULT_CIVILIZATION_INSIGHT_TREND_JSON = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_insight_trend_v211.json"
)
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_self_heal_policy_v063.json")


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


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


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _effectiveness_score(effectiveness: str) -> float:
    s = str(effectiveness)
    if s == "success":
        return 1.0
    if s == "partial":
        return 0.5
    return 0.0


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, _to_float(v, 0.0)))


def build_self_heal_policy_v063(
    *,
    history_jsonl: Path,
    output_json: Path,
    civilization_insight_json: Path | None = None,
    civilization_insight_trend_json: Path | None = None,
    window_rows: int = 120,
) -> Path:
    rows = _read_jsonl(history_jsonl)
    civ_insight = _read_json(civilization_insight_json) if civilization_insight_json else {}
    civ_trend = _read_json(civilization_insight_trend_json) if civilization_insight_trend_json else {}
    recent = rows[-max(1, int(window_rows)) :]

    triggered_rows = [
        r
        for r in recent
        if isinstance(r, dict)
        and isinstance(r.get("action"), dict)
        and bool(r.get("action", {}).get("rerun", False))
    ]
    if not triggered_rows:
        civ_status = str(civ_insight.get("status", "healthy"))
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.7",
            "sample_count": 0,
            "recommended_policy": {
                "depth_boost_bias": 0.5,
                "reset_preference": 0.3,
                "rerun_priority": 0.7,
                "guard_max_depth_boost": 2,
            },
            "effectiveness_summary": {
                "strong_heal_success": 0.0,
                "reset_success": 0.0,
                "rerun_only_success": 0.0,
                "overall_success": 0.0,
            },
            "treatment_mix": {
                "strong_heal_ratio": 0.0,
                "reset_ratio": 0.0,
            },
            "over_treatment_risk": "low",
            "driver_policy": {},
            "detected_patterns": [],
            "civilization_insight": {
                "status": civ_status,
                "diversity_risk": 0.0,
                "bias_risk": 0.0,
                "pressure_risk": 0.0,
                "overall_stability": 1.0,
                "warnings": [],
            },
            "civilization_adjustments": {
                "depth_limit": 2,
                "reset_boost": 0.0,
                "branch_bias": "balanced",
                "mode": "safe" if civ_status == "critical" else "normal",
            },
            "civilization_trend": {
                "collapse_risk": _clamp01(_to_float(civ_trend.get("collapse_risk", 0.0), 0.0)),
                "trend_flags": [
                    str(x)
                    for x in (civ_trend.get("trend_flags", []) if isinstance(civ_trend.get("trend_flags"), list) else [])
                ],
                "trend_adjustments": (
                    civ_trend.get("trend_adjustments", {})
                    if isinstance(civ_trend.get("trend_adjustments"), dict)
                    else {}
                ),
            },
        }
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return output_json

    weighted_sum = 0.0
    weight_count = 0.0
    boost_weighted = 0.0
    reset_weighted = 0.0
    rerun_weighted = 0.0

    strong_rows: List[Dict[str, Any]] = []
    reset_rows: List[Dict[str, Any]] = []
    rerun_only_rows: List[Dict[str, Any]] = []
    overall_scores: List[float] = []

    by_driver: Dict[str, Dict[str, float]] = {}
    strong_heal_count = 0.0
    reset_count = 0.0

    for r in triggered_rows:
        action = r.get("action", {}) if isinstance(r.get("action"), dict) else {}
        eff = _effectiveness_score(str(r.get("effectiveness", "failure")))
        overall_scores.append(eff)
        w = 0.5 + eff
        weight_count += w
        weighted_sum += eff

        boost = int(action.get("depth_boost", 0) or 0)
        reset = bool(action.get("reset", False))
        rerun = bool(action.get("rerun", False))

        boost_weighted += w * min(max(boost, 0), 3) / 3.0
        reset_weighted += w * (1.0 if reset else 0.0)
        rerun_weighted += w * (1.0 if rerun else 0.0)

        if boost >= 2:
            strong_rows.append(r)
            strong_heal_count += 1.0
        if reset:
            reset_rows.append(r)
            reset_count += 1.0
        if rerun and (not reset) and boost <= 1:
            rerun_only_rows.append(r)

        before = r.get("before", {}) if isinstance(r.get("before"), dict) else {}
        drivers = before.get("drivers", []) if isinstance(before.get("drivers"), list) else []
        for d in drivers:
            key = str(d)
            slot = by_driver.setdefault(key, {"count": 0.0, "score": 0.0, "boost2_success": 0.0, "boost2_count": 0.0})
            slot["count"] += 1.0
            slot["score"] += eff
            if reset:
                slot["reset_count"] = slot.get("reset_count", 0.0) + 1.0
                slot["reset_score"] = slot.get("reset_score", 0.0) + eff
            if boost >= 2:
                slot["boost2_count"] += 1.0
                slot["boost2_success"] += eff

    def _avg_eff(sub: List[Dict[str, Any]]) -> float:
        if not sub:
            return 0.0
        return sum(_effectiveness_score(str(x.get("effectiveness", "failure"))) for x in sub) / float(len(sub))

    overall_success = (sum(overall_scores) / float(len(overall_scores))) if overall_scores else 0.0
    strong_heal_ratio = strong_heal_count / float(len(triggered_rows)) if triggered_rows else 0.0
    reset_ratio = reset_count / float(len(triggered_rows)) if triggered_rows else 0.0

    over_treatment_risk = "low"
    guard_max_depth_boost = 2
    if strong_heal_ratio >= 0.70 and overall_success <= 0.35:
        over_treatment_risk = "high"
        guard_max_depth_boost = 1
    elif strong_heal_ratio >= 0.55 and overall_success <= 0.50:
        over_treatment_risk = "medium"
        guard_max_depth_boost = 2

    recommended_policy = {
        "depth_boost_bias": _clamp01(boost_weighted / max(weight_count, 1e-9)),
        "reset_preference": _clamp01(reset_weighted / max(weight_count, 1e-9)),
        "rerun_priority": _clamp01(rerun_weighted / max(weight_count, 1e-9)),
        "guard_max_depth_boost": guard_max_depth_boost,
    }

    patterns: List[str] = []
    driver_policy: Dict[str, Dict[str, Any]] = {}
    for driver, stats in sorted(by_driver.items(), key=lambda kv: kv[1]["count"], reverse=True):
        count = stats["count"]
        if count < 3.0:
            continue
        avg = stats["score"] / max(count, 1e-9)
        b2c = stats["boost2_count"]
        prefer_depth_boost2 = False
        prefer_reset = False
        if b2c >= 2.0:
            b2avg = stats["boost2_success"] / max(b2c, 1e-9)
            if b2avg - avg >= 0.15:
                prefer_depth_boost2 = True
                patterns.append(f"driver:{driver} -> depth_boost>=2 effective")
        rc = float(stats.get("reset_count", 0.0))
        if rc >= 2.0:
            ravg = float(stats.get("reset_score", 0.0)) / max(rc, 1e-9)
            if ravg - avg >= 0.10:
                prefer_reset = True
                patterns.append(f"driver:{driver} -> reset effective")
        driver_policy[driver] = {
            "sample_count": int(count),
            "avg_effectiveness": _clamp01(avg),
            "prefer_depth_boost2": prefer_depth_boost2,
            "prefer_reset": prefer_reset,
        }
        # Keep scanning all drivers so policy covers the full observed space.

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v0.7",
        "sample_count": len(triggered_rows),
        "recommended_policy": recommended_policy,
        "effectiveness_summary": {
            "strong_heal_success": _avg_eff(strong_rows),
            "reset_success": _avg_eff(reset_rows),
            "rerun_only_success": _avg_eff(rerun_only_rows),
            "overall_success": overall_success,
        },
        "treatment_mix": {
            "strong_heal_ratio": strong_heal_ratio,
            "reset_ratio": reset_ratio,
        },
        "over_treatment_risk": over_treatment_risk,
        "driver_policy": driver_policy,
        "detected_patterns": patterns,
    }

    civ_flags = civ_insight.get("flags", []) if isinstance(civ_insight.get("flags"), list) else []
    civ_metrics = civ_insight.get("metrics", {}) if isinstance(civ_insight.get("metrics"), dict) else {}
    civ_status = str(civ_insight.get("status", "healthy"))
    diversity_ratio = _clamp01(_to_float(civ_metrics.get("diversity_ratio", 0.7), 0.7))
    specialization_ratio = _clamp01(
        max(
            _to_float(civ_metrics.get("depth_heavy_ratio", 0.0), 0.0),
            _to_float(civ_metrics.get("reset_heavy_ratio", 0.0), 0.0),
            _to_float(civ_metrics.get("conservative_ratio", 0.0), 0.0),
        )
    )
    pressure_ratio = _clamp01(
        max(
            _to_float(civ_metrics.get("dominance_gap", 0.0), 0.0),
            _to_float(civ_metrics.get("selection_concentration", 0.0), 0.0),
        )
    )
    diversity_risk = _clamp01((0.35 - diversity_ratio) / 0.35) if diversity_ratio < 0.35 else 0.0
    bias_risk = _clamp01((specialization_ratio - 0.65) / 0.35) if specialization_ratio > 0.65 else 0.0
    pressure_risk = _clamp01((pressure_ratio - 0.30) / 0.70) if pressure_ratio > 0.30 else 0.0
    if "low_diversity" in civ_flags:
        diversity_risk = max(diversity_risk, 0.8)
    if "over_specialized" in civ_flags:
        bias_risk = max(bias_risk, 0.8)
    if "dominance_risk" in civ_flags or "stagnation_risk" in civ_flags:
        pressure_risk = max(pressure_risk, 0.7)
    if civ_status == "critical":
        diversity_risk = max(diversity_risk, 0.7)
        bias_risk = max(bias_risk, 0.7)
        pressure_risk = max(pressure_risk, 0.7)

    overall_stability = _clamp01(1.0 - (0.40 * diversity_risk + 0.35 * bias_risk + 0.25 * pressure_risk))
    warnings: List[str] = []
    if diversity_risk >= 0.5:
        warnings.append("diversity_risk")
    if bias_risk >= 0.5:
        warnings.append("bias_risk")
    if pressure_risk >= 0.5:
        warnings.append("pressure_risk")
    if civ_status == "critical":
        warnings.append("civilization_critical")

    depth_limit = int(recommended_policy.get("guard_max_depth_boost", 2))
    if pressure_risk >= 0.6 or bias_risk >= 0.6:
        depth_limit = min(depth_limit, 1)
    reset_boost = _clamp01(0.15 + 0.55 * diversity_risk + 0.20 * pressure_risk)
    branch_bias = "balanced"
    if bias_risk >= 0.6:
        branch_bias = "conservative"
    elif diversity_risk >= 0.6:
        branch_bias = "exploratory"
    mode = "safe" if (civ_status == "critical" or overall_stability < 0.5) else "normal"

    # v2.1.2: trend-based civilization adjustment (time-axis aware override)
    trend_adjustments = (
        civ_trend.get("trend_adjustments", {}) if isinstance(civ_trend.get("trend_adjustments"), dict) else {}
    )
    trend_flags = civ_trend.get("trend_flags", []) if isinstance(civ_trend.get("trend_flags"), list) else []
    collapse_risk = _clamp01(_to_float(civ_trend.get("collapse_risk", 0.0), 0.0))
    trend_mode = str(trend_adjustments.get("mode", "")).strip()
    trend_depth_limit = int(_to_float(trend_adjustments.get("depth_limit", depth_limit), depth_limit))
    trend_reset_boost = _clamp01(_to_float(trend_adjustments.get("reset_boost", reset_boost), reset_boost))
    trend_branch_bias = str(trend_adjustments.get("branch_bias", branch_bias)).strip() or branch_bias

    if trend_mode == "safe" or collapse_risk >= 0.8:
        mode = "safe"
    depth_limit = min(depth_limit, max(0, trend_depth_limit))
    reset_boost = max(reset_boost, trend_reset_boost)
    branch_bias = trend_branch_bias
    if "risk_up" in trend_flags and "stability_down" in trend_flags:
        mode = "safe"
        depth_limit = min(depth_limit, 1)
        reset_boost = max(reset_boost, 0.6)
    if "divergence" in trend_flags:
        mode = "safe"
        depth_limit = min(depth_limit, 1)
        reset_boost = max(reset_boost, 0.75)

    payload["civilization_insight"] = {
        "status": civ_status,
        "diversity_risk": diversity_risk,
        "bias_risk": bias_risk,
        "pressure_risk": pressure_risk,
        "overall_stability": overall_stability,
        "warnings": warnings,
    }
    payload["civilization_adjustments"] = {
        "depth_limit": depth_limit,
        "reset_boost": reset_boost,
        "branch_bias": branch_bias,
        "mode": mode,
    }
    payload["civilization_trend"] = {
        "collapse_risk": collapse_risk,
        "trend_flags": [str(x) for x in trend_flags],
        "trend_adjustments": {
            "mode": trend_mode or mode,
            "depth_limit": trend_depth_limit,
            "reset_boost": trend_reset_boost,
            "branch_bias": trend_branch_bias,
        },
    }

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build self-heal policy from outcome history (v0.6.3).")
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_JSONL))
    p.add_argument("--civilization-insight-json", default=str(DEFAULT_CIVILIZATION_INSIGHT_JSON))
    p.add_argument(
        "--civilization-insight-trend-json",
        default=str(DEFAULT_CIVILIZATION_INSIGHT_TREND_JSON),
    )
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    p.add_argument("--window-rows", type=int, default=120)
    args = p.parse_args()

    out = build_self_heal_policy_v063(
        history_jsonl=Path(args.history_jsonl),
        output_json=Path(args.output_json),
        civilization_insight_json=Path(args.civilization_insight_json),
        civilization_insight_trend_json=Path(args.civilization_insight_trend_json),
        window_rows=max(1, int(args.window_rows)),
    )
    print(f"convergence_self_heal_policy_json={out}")


if __name__ == "__main__":
    main()
