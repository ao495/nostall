"""Civilization Alignment Kernel engine (36th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _check(pass_cond: bool, warn_cond: bool) -> str:
    if pass_cond:
        return "PASS"
    if warn_cond:
        return "WARN"
    return "FAIL"


def build_kernel(
    ci_data: Dict[str, Any],
    ci_history: List[Dict[str, Any]],
    lattice: Dict[str, Any],
    forecast: Dict[str, Any],
    navigation: Dict[str, Any],
    actuator: Dict[str, Any],
    autodrive: Dict[str, Any],
    judge: Dict[str, Any],
    metasupervisor: Dict[str, Any],
    metapolicy: Dict[str, Any],
    flow: Dict[str, Any],
    steering: Dict[str, Any],
    priority: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    ci = _safe_float(ci_data.get("ci"), 0.0)

    ci_vals = [_safe_float(x.get("ci"), ci) for x in ci_history[-5:] if isinstance(x, dict)]
    ci_drop_3 = False
    if len(ci_vals) >= 3:
        ci_drop_3 = (ci_vals[-3] - ci_vals[-1]) > 0.05
    ci_trend_5_negative = False
    if len(ci_vals) >= 5:
        ci_trend_5_negative = ci_vals[-1] < ci_vals[0]

    lmetrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    tension = _safe_float(lmetrics.get("tension"), 0.0)
    cohesion = _safe_float(lmetrics.get("cohesion"), 0.0)
    entropy = _safe_float(lmetrics.get("entropy"), 0.0)

    fsum = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}
    decline_risk = _safe_float(fsum.get("decline_risk"), 0.0)
    peak_prob = _safe_float(fsum.get("peak_probability"), 0.0)

    flow_rate = _safe_float(flow.get("flow_rate"), 0.0)
    flow_ratio = flow.get("ratio", {}) if isinstance(flow.get("ratio"), dict) else {}
    novelty = _safe_float(flow_ratio.get("novelty"), 0.0)
    repair = _safe_float(flow_ratio.get("repair"), 0.0)

    nvec = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    nav_signal = _safe_float(nvec.get("signal"), 0.0)
    nav_constraint = _safe_float(nvec.get("constraint"), 0.0)
    nav_delta = _safe_float(nvec.get("delta"), 0.0)

    gen_after = int(_safe_float(autodrive.get("generation_after"), _safe_float(actuator.get("generation_after"), 1)))
    steer_after = autodrive.get("steering_after", {}) if isinstance(autodrive.get("steering_after"), dict) else {}
    steer_sum = abs(_safe_float(steer_after.get("signal_target"), 0.0)) + abs(_safe_float(steer_after.get("constraint_target"), 0.0)) + abs(_safe_float(steer_after.get("delta_target"), 0.0))

    # Invariants evaluation
    inv: Dict[str, str] = {}
    inv["ci_drop_guard"] = _check(not ci_drop_3, ci > 0.15)
    inv["ci_floor_guard"] = _check(ci >= 0.15, ci >= 0.10)
    inv["ci_trend_guard"] = _check(not ci_trend_5_negative, ci >= 0.15)

    inv["tension_guard"] = _check(tension <= 1.25, tension <= 1.35)
    inv["entropy_floor_guard"] = _check(entropy >= 0.08, entropy >= 0.05)
    inv["cohesion_guard"] = _check(cohesion >= 0.04, cohesion >= 0.02)

    inv["forecast_decline_guard"] = _check(decline_risk <= 0.30, decline_risk <= 0.40)
    inv["forecast_peak_guard"] = _check(not (peak_prob > 0.50 and novelty >= 0.10), peak_prob <= 0.70)

    inv["navigation_signal_guard"] = _check(abs(nav_signal) <= 0.02, abs(nav_signal) <= 0.03)
    inv["navigation_constraint_guard"] = _check(abs(nav_constraint) <= 0.01, abs(nav_constraint) <= 0.02)
    inv["navigation_delta_guard"] = _check(abs(nav_delta) <= 0.03, abs(nav_delta) <= 0.05)

    inv["generation_step_guard"] = _check(gen_after >= 0, gen_after >= 0)
    inv["repair_mix_guard"] = _check(not (decline_risk > 0.2 and repair < 0.5), repair >= 0.4)
    inv["steering_sum_guard"] = _check(steer_sum <= 0.07, steer_sum <= 0.12)

    policy_phase = str(metapolicy.get("policy_phase", "RiskMitigation"))
    policy_targets = metapolicy.get("policy_targets", {}) if isinstance(metapolicy.get("policy_targets"), dict) else {}
    ci_target = _safe_float(policy_targets.get("ci_target"), ci)
    policy_shift = abs(ci_target - ci)
    inv["policy_phase_guard"] = _check(policy_phase != "Collapse", True)
    inv["policy_yield_guard"] = _check(policy_shift <= 0.10, policy_shift <= 0.20)
    inv["policy_ci_target_guard"] = _check(policy_shift <= 0.05, policy_shift <= 0.10)

    # Hard breaks
    hard_break = any(
        [
            tension > 1.35,
            entropy < 0.05,
            decline_risk > 0.40,
            ci < 0.10,
        ]
    )

    fail_count = sum(1 for v in inv.values() if v == "FAIL")
    warn_count = sum(1 for v in inv.values() if v == "WARN")
    if hard_break:
        kernel_state = "Emergency"
    elif fail_count >= 3:
        kernel_state = "Risk"
    elif warn_count >= 1:
        kernel_state = "Cautious"
    else:
        kernel_state = "Stable"

    global_modifiers = {
        "steering_cap": 0.07,
        "novelty_min": 0.02,
        "repair_min": 0.5,
        "generation_max_step": 1,
    }

    recommendations: Dict[str, Any]
    if kernel_state == "Stable":
        recommendations = {
            "mode": "stable",
            "novelty_boost": 0.02,
            "insight_flow_adjust": 0.05,
            "generation_step": 1,
        }
    elif kernel_state == "Cautious":
        recommendations = {
            "mode": "cautious",
            "repair_boost": 0.10,
            "novelty_suppression": 0.02,
            "steering_delta_cap": 0.01,
        }
    elif kernel_state == "Risk":
        recommendations = {
            "mode": "risk",
            "repair_floor": 0.8,
            "generation_freeze": True,
            "navigation_delta_fixed": 0.0,
        }
    else:
        recommendations = {
            "mode": "emergency",
            "generation_step": 0,
            "steering_zero": True,
            "novelty": 0.0,
            "repair": 1.0,
        }

    guards = {
        "autodrive": {
            "steering_cap": global_modifiers["steering_cap"],
            "repair_min": global_modifiers["repair_min"],
            "generation_max_step": global_modifiers["generation_max_step"],
            "kernel_state": kernel_state,
        },
        "actuator": {
            "generation_max_step": global_modifiers["generation_max_step"],
            "risk_ceiling": 0.8,
            "kernel_state": kernel_state,
        },
        "navigation": {
            "signal_cap": 0.02,
            "constraint_cap": 0.01,
            "delta_cap": 0.03,
            "kernel_state": kernel_state,
        },
        "metapolicy": {
            "ci_target_max_shift": 0.05,
            "policy_yield_cap": 0.10,
            "kernel_state": kernel_state,
        },
        "insight_router": {
            "novelty_min": global_modifiers["novelty_min"],
            "repair_min": global_modifiers["repair_min"],
            "kernel_state": kernel_state,
        },
        "steering": {
            "sum_cap": global_modifiers["steering_cap"],
            "delta_cap_under_tension": 0.02 if tension > 1.25 else 0.05,
            "kernel_state": kernel_state,
        },
        "stabilizer": {
            "force_recovery": kernel_state in {"Risk", "Emergency"},
            "kernel_state": kernel_state,
        },
    }

    warnings: List[str] = []
    if fail_count:
        warnings.append(f"invariant_fail_count={fail_count}")
    if warn_count:
        warnings.append(f"invariant_warn_count={warn_count}")
    if hard_break:
        warnings.append("hard_break_detected")
    if ci_drop_3:
        warnings.append("ci_drop_over_0.05_3cycles")
    if ci_trend_5_negative:
        warnings.append("ci_negative_5cycle_trend")

    output = {
        "kernel_version": "1.0",
        "timestamp": ts,
        "ci_baseline": round(ci, 4),
        "risk_ceiling": 0.8,
        "tension_ceiling": 1.25,
        "entropy_floor": 0.08,
        "invariants": inv,
        "global_modifiers": global_modifiers,
        "kernel_state": kernel_state,
        "warnings": warnings,
        "recommendations": recommendations,
        "metrics": {
            "ci": round(ci, 4),
            "tension": round(tension, 4),
            "cohesion": round(cohesion, 4),
            "entropy": round(entropy, 4),
            "decline_risk": round(decline_risk, 4),
            "flow_rate": round(flow_rate, 4),
            "repair_ratio": round(repair, 4),
            "novelty_ratio": round(novelty, 4),
        },
    }
    guards_payload = {"timestamp": ts, "kernel_state": kernel_state, "guards": guards}
    summary = {
        "kernel_state": kernel_state,
        "hard_break": hard_break,
        "fail_count": fail_count,
        "warn_count": warn_count,
        "warnings": warnings,
        "recommendations": recommendations,
    }
    history = {
        "timestamp": ts,
        "kernel_state": kernel_state,
        "ci": round(ci, 4),
        "tension": round(tension, 4),
        "entropy": round(entropy, 4),
        "decline_risk": round(decline_risk, 4),
        "fail_count": fail_count,
        "warn_count": warn_count,
        "hard_break": hard_break,
    }
    return {"output": output, "guards": guards_payload, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Alignment Kernel engine.")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--civilization-index-history-jsonl", default="no_stall/research/civilization_index_history.jsonl")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--civilization-metasupervisor-output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--civilization-metapolicy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--insight-priority-json", default="no_stall/research/insight_priority.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_alignment_kernel.json")
    parser.add_argument("--output-guards-json", default="no_stall/research/civilization_alignment_kernel_guards.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_alignment_kernel_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_alignment_kernel_history.jsonl")
    args = parser.parse_args()

    ci_data = _read_json(Path(args.civilization_index_json))
    ci_history = _read_jsonl(Path(args.civilization_index_history_jsonl))
    lattice = _read_json(Path(args.civilization_lattice_json))
    forecast = _read_json(Path(args.civilization_forecast_json))
    navigation = _read_json(Path(args.civilization_navigation_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    judge = _read_json(Path(args.civilization_judge_output_json))
    metasupervisor = _read_json(Path(args.civilization_metasupervisor_output_json))
    metapolicy = _read_json(Path(args.civilization_metapolicy_json))
    flow = _read_json(Path(args.insight_flow_profile_json))
    steering = _read_json(Path(args.insight_steering_profile_json))
    priority = _read_json(Path(args.insight_priority_json))

    rows = build_kernel(
        ci_data=ci_data,
        ci_history=ci_history,
        lattice=lattice,
        forecast=forecast,
        navigation=navigation,
        actuator=actuator,
        autodrive=autodrive,
        judge=judge,
        metasupervisor=metasupervisor,
        metapolicy=metapolicy,
        flow=flow,
        steering=steering,
        priority=priority,
    )

    p_out = Path(args.output_json)
    p_guards = Path(args.output_guards_json)
    p_summary = Path(args.output_summary_json)
    p_history = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_guards.write_text(json.dumps(rows["guards"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_history.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_alignment_kernel_json={p_out}")
    print(f"civilization_alignment_kernel_guards_json={p_guards}")
    print(f"civilization_alignment_kernel_summary_json={p_summary}")
    print(f"civilization_alignment_kernel_history_jsonl={p_history}")


if __name__ == "__main__":
    main()
