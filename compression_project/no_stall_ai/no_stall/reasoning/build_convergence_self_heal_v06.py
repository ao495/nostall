from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_DRIFT_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_DRIFT_HISTORY_JSONL = Path("no_stall/reasoning/output/convergence_drift_history_v04.jsonl")
DEFAULT_ANOMALY_JSON = Path("no_stall/reasoning/output/convergence_anomaly_v03.json")
DEFAULT_POLICY_JSON = Path("no_stall/reasoning/output/convergence_self_heal_policy_v063.json")
DEFAULT_CIVILIZATION_INSIGHT_JSON = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json"
)
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_self_heal_v06.json")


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


def _slope(vals: List[float]) -> float:
    if len(vals) < 2:
        return 0.0
    return (vals[-1] - vals[0]) / float(len(vals) - 1)


def evaluate_convergence_self_heal_v06(
    drift_forecast: Dict[str, Any],
    anomaly: Dict[str, Any],
    drift_history_rows: List[Dict[str, Any]],
    policy: Dict[str, Any] | None = None,
    civilization_insight: Dict[str, Any] | None = None,
    *,
    window_days: int = 7,
) -> Dict[str, Any]:
    recent = [r for r in drift_history_rows if isinstance(r, dict)][-max(2, int(window_days)) :]
    likelihood_vals = [_to_float(r.get("likelihood", 0.0), 0.0) for r in recent]
    slope_7d = _slope(likelihood_vals)

    likelihood = _to_float(drift_forecast.get("likelihood", 0.0), 0.0)
    level = str(drift_forecast.get("level", "Low"))
    anomaly_status = str(anomaly.get("status", "OK"))

    reasons: List[str] = []
    severity = "none"
    action = "none"
    rerun_converge = False
    reset_filter_weights = False
    heal_depth_boost = 0

    if anomaly_status == "Critical" or level == "High" or likelihood >= 0.75:
        severity = "high"
        action = "hard_reconverge"
        rerun_converge = True
        reset_filter_weights = True
        heal_depth_boost = 2
        reasons.append("critical_or_high_drift")
    elif anomaly_status == "Warning" or (likelihood >= 0.45 and slope_7d > 0.07):
        severity = "medium"
        action = "soft_reconverge"
        rerun_converge = True
        reset_filter_weights = False
        heal_depth_boost = 1
        reasons.append("warning_or_accelerating_drift")
    elif slope_7d > 0.12:
        severity = "medium"
        action = "soft_reconverge"
        rerun_converge = True
        heal_depth_boost = 1
        reasons.append("high_risk_acceleration")
    else:
        reasons.append("stable")

    policy_obj = policy if isinstance(policy, dict) else {}
    civ_insight_obj = civilization_insight if isinstance(civilization_insight, dict) else {}
    rec_policy = (
        policy_obj.get("recommended_policy", {})
        if isinstance(policy_obj.get("recommended_policy"), dict)
        else {}
    )
    depth_boost_bias = _to_float(rec_policy.get("depth_boost_bias", 0.5), 0.5)
    reset_preference = _to_float(rec_policy.get("reset_preference", 0.3), 0.3)
    rerun_priority = _to_float(rec_policy.get("rerun_priority", 0.7), 0.7)

    policy_applied = False
    active_drivers = drift_forecast.get("drivers", []) if isinstance(drift_forecast.get("drivers"), list) else []
    driver_policy = (
        policy_obj.get("driver_policy", {})
        if isinstance(policy_obj.get("driver_policy"), dict)
        else {}
    )
    guard_max_depth_boost = int(rec_policy.get("guard_max_depth_boost", 3) or 3)
    over_treatment_risk = str(policy_obj.get("over_treatment_risk", "low"))
    if rerun_converge:
        for d in active_drivers:
            dp = driver_policy.get(str(d), {})
            if not isinstance(dp, dict):
                continue
            if bool(dp.get("prefer_depth_boost2", False)) and heal_depth_boost < 2:
                heal_depth_boost = 2
                reasons.append(f"policy_driver_depth:{d}")
                policy_applied = True
            if bool(dp.get("prefer_reset", False)) and not reset_filter_weights:
                reset_filter_weights = True
                reasons.append(f"policy_driver_reset:{d}")
                policy_applied = True

        if severity == "high" and depth_boost_bias >= 0.70 and heal_depth_boost < 3:
            heal_depth_boost = min(3, heal_depth_boost + 1)
            reasons.append("policy_depth_boost_up")
            policy_applied = True
        elif severity == "medium" and depth_boost_bias >= 0.75 and heal_depth_boost < 2:
            heal_depth_boost = 2
            reasons.append("policy_depth_boost_to_2")
            policy_applied = True

        if reset_preference >= 0.80 and not reset_filter_weights:
            reset_filter_weights = True
            reasons.append("policy_reset_enabled")
            policy_applied = True

        if rerun_priority <= 0.20 and severity == "medium":
            # 強い抑制ポリシー時のみ medium 再収束を停止し、観測モードへ。
            rerun_converge = False
            action = "monitor_only"
            reasons.append("policy_rerun_suppressed")
            policy_applied = True

        if guard_max_depth_boost >= 0 and heal_depth_boost > guard_max_depth_boost:
            heal_depth_boost = max(0, guard_max_depth_boost)
            reasons.append("policy_depth_guard")
            policy_applied = True

        if over_treatment_risk == "high" and severity == "medium" and reset_filter_weights:
            reset_filter_weights = False
            reasons.append("policy_over_treatment_reset_guard")
            policy_applied = True

        civ_policy = (
            policy_obj.get("civilization_adjustments", {})
            if isinstance(policy_obj.get("civilization_adjustments"), dict)
            else {}
        )
        civ_mode = str(civ_policy.get("mode", "normal"))
        civ_depth_limit = int(_to_float(civ_policy.get("depth_limit", 3), 3))
        civ_reset_boost = _to_float(civ_policy.get("reset_boost", 0.0), 0.0)
        civ_branch_bias = str(civ_policy.get("branch_bias", "balanced"))

        if civ_mode == "safe" and severity in {"medium", "high"}:
            rerun_converge = True
            reset_filter_weights = True
            reasons.append("civilization_safe_mode")
            policy_applied = True
        if civ_depth_limit >= 0 and heal_depth_boost > civ_depth_limit:
            heal_depth_boost = max(0, civ_depth_limit)
            reasons.append("civilization_depth_limit")
            policy_applied = True
        if civ_reset_boost >= 0.45 and severity in {"medium", "high"} and not reset_filter_weights:
            reset_filter_weights = True
            reasons.append("civilization_reset_boost")
            policy_applied = True
        if civ_branch_bias == "conservative" and severity == "medium" and heal_depth_boost > 1:
            heal_depth_boost = 1
            reasons.append("civilization_conservative_bias")
            policy_applied = True

    civ_risk = (
        policy_obj.get("civilization_insight", {})
        if isinstance(policy_obj.get("civilization_insight"), dict)
        else {}
    )
    if not civ_risk and isinstance(civ_insight_obj.get("metrics"), dict):
        flags = civ_insight_obj.get("flags", []) if isinstance(civ_insight_obj.get("flags"), list) else []
        metrics = civ_insight_obj.get("metrics", {})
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
        diversity_risk = 0.0 if diversity_ratio >= 0.35 else _to_float((0.35 - diversity_ratio) / 0.35, 0.0)
        bias_risk = 0.0 if specialization <= 0.65 else _to_float((specialization - 0.65) / 0.35, 0.0)
        pressure_risk = 0.0 if pressure <= 0.30 else _to_float((pressure - 0.30) / 0.70, 0.0)
        if "low_diversity" in flags:
            diversity_risk = max(diversity_risk, 0.8)
        if "over_specialized" in flags:
            bias_risk = max(bias_risk, 0.8)
        if "dominance_risk" in flags or "stagnation_risk" in flags:
            pressure_risk = max(pressure_risk, 0.7)
        civ_risk = {
            "status": str(civ_insight_obj.get("status", "healthy")),
            "diversity_risk": _clamp01(diversity_risk),
            "bias_risk": _clamp01(bias_risk),
            "pressure_risk": _clamp01(pressure_risk),
            "overall_stability": _clamp01(
                1.0 - (0.40 * _clamp01(diversity_risk) + 0.35 * _clamp01(bias_risk) + 0.25 * _clamp01(pressure_risk))
            ),
            "warnings": [],
        }

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v0.6",
        "triggered": bool(rerun_converge),
        "severity": severity,
        "action": action,
        "reasons": reasons,
        "metrics": {
            "likelihood": likelihood,
            "level": level,
            "anomaly_status": anomaly_status,
            "slope_7d": slope_7d,
            "window_days": int(window_days),
            "sample_count": len(recent),
        },
        "actions": {
            "rerun_converge_v01": rerun_converge,
            "reset_filter_weights": reset_filter_weights,
            "heal_depth_boost": heal_depth_boost,
        },
        "policy": {
            "applied": policy_applied,
            "depth_boost_bias": depth_boost_bias,
            "reset_preference": reset_preference,
            "rerun_priority": rerun_priority,
            "guard_max_depth_boost": guard_max_depth_boost,
            "over_treatment_risk": over_treatment_risk,
            "active_drivers": [str(x) for x in active_drivers],
        },
        "civilization_insight": {
            "status": str(civ_risk.get("status", "healthy")),
            "diversity_risk": _to_float(civ_risk.get("diversity_risk", 0.0), 0.0),
            "bias_risk": _to_float(civ_risk.get("bias_risk", 0.0), 0.0),
            "pressure_risk": _to_float(civ_risk.get("pressure_risk", 0.0), 0.0),
            "overall_stability": _to_float(civ_risk.get("overall_stability", 1.0), 1.0),
            "warnings": [str(x) for x in civ_risk.get("warnings", [])] if isinstance(civ_risk.get("warnings"), list) else [],
        },
        "civilization_adjustments": {
            "depth_limit": int(
                _to_float(
                    (
                        policy_obj.get("civilization_adjustments", {})
                        if isinstance(policy_obj.get("civilization_adjustments"), dict)
                        else {}
                    ).get("depth_limit", 3),
                    3,
                )
            ),
            "reset_boost": _to_float(
                (
                    policy_obj.get("civilization_adjustments", {})
                    if isinstance(policy_obj.get("civilization_adjustments"), dict)
                    else {}
                ).get("reset_boost", 0.0),
                0.0,
            ),
            "branch_bias": str(
                (
                    policy_obj.get("civilization_adjustments", {})
                    if isinstance(policy_obj.get("civilization_adjustments"), dict)
                    else {}
                ).get("branch_bias", "balanced")
            ),
            "mode": str(
                (
                    policy_obj.get("civilization_adjustments", {})
                    if isinstance(policy_obj.get("civilization_adjustments"), dict)
                    else {}
                ).get("mode", "normal")
            ),
        },
    }


def build_convergence_self_heal_v06(
    *,
    drift_forecast_json: Path,
    drift_history_jsonl: Path,
    anomaly_json: Path,
    policy_json: Path | None = None,
    civilization_insight_json: Path | None = None,
    output_json: Path,
    window_days: int = 7,
) -> Path:
    drift_forecast = _read_json(drift_forecast_json)
    drift_history = _read_jsonl(drift_history_jsonl)
    anomaly = _read_json(anomaly_json)
    policy = _read_json(policy_json) if policy_json else {}
    civilization_insight = _read_json(civilization_insight_json) if civilization_insight_json else {}
    payload = evaluate_convergence_self_heal_v06(
        drift_forecast,
        anomaly,
        drift_history,
        policy,
        civilization_insight,
        window_days=window_days,
    )
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build convergence self-heal decision (v0.6).")
    p.add_argument("--drift-forecast-json", default=str(DEFAULT_DRIFT_FORECAST_JSON))
    p.add_argument("--drift-history-jsonl", default=str(DEFAULT_DRIFT_HISTORY_JSONL))
    p.add_argument("--anomaly-json", default=str(DEFAULT_ANOMALY_JSON))
    p.add_argument("--policy-json", default=str(DEFAULT_POLICY_JSON))
    p.add_argument("--civilization-insight-json", default=str(DEFAULT_CIVILIZATION_INSIGHT_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    p.add_argument("--window-days", type=int, default=7)
    args = p.parse_args()

    out = build_convergence_self_heal_v06(
        drift_forecast_json=Path(args.drift_forecast_json),
        drift_history_jsonl=Path(args.drift_history_jsonl),
        anomaly_json=Path(args.anomaly_json),
        policy_json=Path(args.policy_json),
        civilization_insight_json=Path(args.civilization_insight_json),
        output_json=Path(args.output_json),
        window_days=max(2, int(args.window_days)),
    )
    print(f"convergence_self_heal_json={out}")


if __name__ == "__main__":
    main()
