"""Civilization Policy-Orchestrator engine (35th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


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


def _normalize_mix(p: float, n: float, r: float) -> Tuple[float, float, float]:
    p = max(0.0, p)
    n = max(0.0, n)
    r = max(0.0, r)
    s = p + n + r
    if s <= 1e-9:
        return 0.2, 0.2, 0.6
    return p / s, n / s, r / s


def _phase_from_ci(ci: float) -> str:
    if ci < 0.20:
        return "Recovery"
    if ci < 0.40:
        return "Stability"
    if ci < 0.60:
        return "Growth"
    if ci < 0.80:
        return "Peak"
    return "Convergence"


def build_orchestrator(
    metapolicy: Dict[str, Any],
    metasupervisor: Dict[str, Any],
    autodrive: Dict[str, Any],
    actuator: Dict[str, Any],
    judge: Dict[str, Any],
    navigation: Dict[str, Any],
    forecast: Dict[str, Any],
    ci: Dict[str, Any],
    ci_history: List[Dict[str, Any]],
    autodrive_history: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    policy_phase = str(metapolicy.get("policy_phase", "RiskMitigation"))
    policy_window = int(_safe_float(metapolicy.get("policy_window"), 30.0))
    targets = (
        metapolicy.get("policy_targets", {})
        if isinstance(metapolicy.get("policy_targets"), dict)
        else {}
    )
    constraints = (
        metapolicy.get("policy_constraints", {})
        if isinstance(metapolicy.get("policy_constraints"), dict)
        else {}
    )

    max_mix_shift = _clip(_safe_float(constraints.get("max_mix_shift"), 0.15), 0.01, 0.30)
    max_steering_shift = _clip(_safe_float(constraints.get("max_steering_shift"), 0.05), 0.01, 0.10)
    max_generation_shift = int(_clip(_safe_float(constraints.get("max_generation_shift"), 1.0), 1, 2))
    risk_weight = constraints.get("risk_weight", {}) if isinstance(constraints.get("risk_weight"), dict) else {}

    # Before states
    auto_mix = autodrive.get("mix_after", {}) if isinstance(autodrive.get("mix_after"), dict) else {}
    before_mix = {
        "priority": _safe_float(auto_mix.get("priority"), 0.0),
        "novelty": _safe_float(auto_mix.get("novelty"), 0.0),
        "repair": _safe_float(auto_mix.get("repair"), 1.0),
    }
    steer_before = autodrive.get("steering_after", {}) if isinstance(autodrive.get("steering_after"), dict) else {}
    steer_before = {
        "signal": _safe_float(steer_before.get("signal_target"), _safe_float(autodrive.get("steering_before", {}).get("signal"), 0.0)),
        "constraint": _safe_float(steer_before.get("constraint_target"), _safe_float(autodrive.get("steering_before", {}).get("constraint"), 0.0)),
        "delta": _safe_float(steer_before.get("delta_target"), _safe_float(autodrive.get("steering_before", {}).get("delta"), 0.0)),
    }
    generation_before = int(_safe_float(autodrive.get("generation_after"), _safe_float(actuator.get("generation_after"), 1.0)))

    target_mix = targets.get("insight_mix_target", {}) if isinstance(targets.get("insight_mix_target"), dict) else {}
    p_t = _safe_float(target_mix.get("priority"), before_mix["priority"])
    n_t = _safe_float(target_mix.get("novelty"), before_mix["novelty"])
    r_t = _safe_float(target_mix.get("repair"), before_mix["repair"])
    p_t, n_t, r_t = _normalize_mix(p_t, n_t, r_t)

    # Guarded mix propagation.
    p_n = _clip(p_t, before_mix["priority"] - max_mix_shift, before_mix["priority"] + max_mix_shift)
    n_n = _clip(n_t, before_mix["novelty"] - max_mix_shift, before_mix["novelty"] + max_mix_shift)
    r_n = _clip(r_t, before_mix["repair"] - max_mix_shift, before_mix["repair"] + max_mix_shift)
    p_n, n_n, r_n = _normalize_mix(p_n, n_n, r_n)
    mix_after = {"priority": round(p_n, 4), "novelty": round(n_n, 4), "repair": round(r_n, 4)}

    target_steering = targets.get("steering_target", {}) if isinstance(targets.get("steering_target"), dict) else {}
    s_t = _safe_float(target_steering.get("signal"), steer_before["signal"])
    c_t = _safe_float(target_steering.get("constraint"), steer_before["constraint"])
    d_t = _safe_float(target_steering.get("delta"), steer_before["delta"])

    s_n = _clip(s_t, steer_before["signal"] - max_steering_shift, steer_before["signal"] + max_steering_shift)
    c_n = _clip(c_t, steer_before["constraint"] - max_steering_shift, steer_before["constraint"] + max_steering_shift)
    d_n = _clip(d_t, steer_before["delta"] - max_steering_shift, steer_before["delta"] + max_steering_shift)
    steer_after = {"signal": round(s_n, 4), "constraint": round(c_n, 4), "delta": round(d_n, 4)}

    target_gen = int(_safe_float(targets.get("generation_plan", {}).get("target_generation"), generation_before))
    gen_after = generation_before + int(_clip(target_gen - generation_before, -max_generation_shift, max_generation_shift))

    risk_limit = _clip(_safe_float(targets.get("risk_limit"), 0.35), 0.0, 0.8)
    cohesion_target = _clip(_safe_float(targets.get("cohesion_target"), 0.12), 0.0, 0.5)

    # Propagation mapping per layer.
    judge_feedback = judge.get("feedback_vector", {}) if isinstance(judge.get("feedback_vector"), dict) else {}
    nav_vec = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    fsum = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}

    propagated = {
        "insight_router": {
            "mix_before": {k: round(v, 4) for k, v in before_mix.items()},
            "mix_after": mix_after,
            "policy_phase": policy_phase,
        },
        "steering_engine": {
            "before": {k: round(v, 4) for k, v in steer_before.items()},
            "after": steer_after,
            "max_shift": max_steering_shift,
        },
        "actuator_engine": {
            "generation_before": generation_before,
            "generation_after": gen_after,
            "risk_limit": round(risk_limit, 4),
            "cohesion_target": round(cohesion_target, 4),
        },
        "autodrive_engine": {
            "policy_phase": policy_phase,
            "mix_target": mix_after,
            "steering_target": steer_after,
            "window": policy_window,
        },
        "judge_engine": {
            "risk_weight": {
                "drift": round(_safe_float(risk_weight.get("drift"), 1.0), 4),
                "entropy": round(_safe_float(risk_weight.get("entropy"), 1.0), 4),
                "nonlinear": round(_safe_float(risk_weight.get("nonlinear"), 1.0), 4),
            },
            "generation_window": policy_window,
            "feedback_hint": judge_feedback,
        },
        "lattice_weights": {
            "cohesion_target": round(cohesion_target, 4),
            "signal_bias": round(_safe_float(nav_vec.get("signal"), 0.0), 4),
        },
        "forecast_modifiers": {
            "policy_window": policy_window,
            "risk_limit": round(risk_limit, 4),
            "growth_probability": round(_safe_float(fsum.get("growth_probability"), 0.0), 4),
        },
    }

    # Global stability assessment from latest 10 points.
    ci_last10 = [_safe_float(x.get("ci"), 0.0) for x in ci_history[-10:] if isinstance(x, dict)]
    ci_trend = (ci_last10[-1] - ci_last10[0]) / max(1, len(ci_last10) - 1) if len(ci_last10) >= 2 else 0.0
    mix_hist = [x.get("mix_after", {}) for x in autodrive_history[-10:] if isinstance(x, dict)]
    mix_variance = 0.0
    if len(mix_hist) >= 2:
        pvals = [_safe_float(m.get("priority"), 0.0) for m in mix_hist if isinstance(m, dict)]
        if pvals:
            mean = sum(pvals) / len(pvals)
            mix_variance = sum((x - mean) ** 2 for x in pvals) / len(pvals)

    expected_ci_shift = _clip(
        0.5 * _safe_float(autodrive.get("expected_ci_gain"), 0.0)
        + 0.3 * _safe_float(navigation.get("expected_impact", {}).get("ci_shift"), 0.0)
        + 0.2 * max(0.0, ci_trend),
        -1.0,
        1.0,
    )
    expected_cohesion_gain = _clip(0.2 * (cohesion_target - 0.0) + 0.1 * _safe_float(nav_vec.get("signal"), 0.0), -1.0, 1.0)

    policy_consistency = _clip(1.0 - mix_variance * 10.0, 0.0, 1.0)
    risk_margin = _clip(risk_limit - _safe_float(fsum.get("decline_risk"), 0.0), -1.0, 1.0)
    cohesion_trajectory = expected_cohesion_gain

    warnings: List[str] = []
    if policy_consistency < 0.4:
        warnings.append("policy_consistency_low")
    if risk_margin < 0.0:
        warnings.append("risk_margin_negative")
    if abs(expected_ci_shift) < 0.001:
        warnings.append("ci_shift_flat")
    if _safe_float(fsum.get("decline_risk"), 0.0) > risk_limit:
        warnings.append("decline_risk_over_limit")

    risk_score = (
        0.4 * max(0.0, -risk_margin)
        + 0.3 * (1.0 - policy_consistency)
        + 0.3 * max(0.0, -cohesion_trajectory)
    )
    if risk_score > 0.66:
        policy_risk_level = "High"
    elif risk_score > 0.33:
        policy_risk_level = "Medium"
    else:
        policy_risk_level = "Low"

    output = {
        "timestamp": ts,
        "policy_phase": policy_phase,
        "policy_window": policy_window,
        "global_directives": {
            "insight_mix": mix_after,
            "steering": steer_after,
            "generation_target": int(gen_after),
            "risk_limit": round(risk_limit, 4),
            "cohesion_target": round(cohesion_target, 4),
        },
        "propagated": propagated,
        "summary": {
            "expected_ci_shift": round(expected_ci_shift, 4),
            "expected_cohesion_gain": round(expected_cohesion_gain, 4),
            "policy_risk_level": policy_risk_level,
            "warnings": warnings,
            "stability": {
                "policy_consistency": round(policy_consistency, 4),
                "ci_trend": round(ci_trend, 6),
                "risk_margin": round(risk_margin, 4),
                "cohesion_trajectory": round(cohesion_trajectory, 4),
            },
        },
    }

    summary = output["summary"] | {
        "policy_phase": policy_phase,
        "policy_window": policy_window,
        "global_directives": output["global_directives"],
    }
    history = {
        "timestamp": ts,
        "policy_phase": policy_phase,
        "expected_ci_shift": round(expected_ci_shift, 4),
        "expected_cohesion_gain": round(expected_cohesion_gain, 4),
        "policy_risk_level": policy_risk_level,
        "warnings": warnings,
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Policy-Orchestrator engine.")
    parser.add_argument("--civilization-metapolicy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--civilization-metasupervisor-output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--civilization-index-history-jsonl", default="no_stall/research/civilization_index_history.jsonl")
    parser.add_argument("--civilization-autodrive-history-jsonl", default="no_stall/research/civilization_autodrive_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_policy_orchestrator.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_policy_orchestrator_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_policy_orchestrator_history.jsonl")
    args = parser.parse_args()

    metapolicy = _read_json(Path(args.civilization_metapolicy_json))
    metasupervisor = _read_json(Path(args.civilization_metasupervisor_output_json))
    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    judge = _read_json(Path(args.civilization_judge_output_json))
    navigation = _read_json(Path(args.civilization_navigation_json))
    forecast = _read_json(Path(args.civilization_forecast_json))
    ci = _read_json(Path(args.civilization_index_json))
    ci_history = _read_jsonl(Path(args.civilization_index_history_jsonl))
    autodrive_history = _read_jsonl(Path(args.civilization_autodrive_history_jsonl))

    rows = build_orchestrator(
        metapolicy=metapolicy,
        metasupervisor=metasupervisor,
        autodrive=autodrive,
        actuator=actuator,
        judge=judge,
        navigation=navigation,
        forecast=forecast,
        ci=ci,
        ci_history=ci_history,
        autodrive_history=autodrive_history,
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_policy_orchestrator_json={p_out}")
    print(f"civilization_policy_orchestrator_summary_json={p_summary}")
    print(f"civilization_policy_orchestrator_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
