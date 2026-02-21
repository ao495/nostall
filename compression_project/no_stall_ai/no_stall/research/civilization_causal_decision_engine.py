"""Civilization Causal-Decision engine (38th line)."""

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


def _normalize_mix(mix: Dict[str, float]) -> Dict[str, float]:
    p = max(0.0, _safe_float(mix.get("priority"), 0.0))
    n = max(0.0, _safe_float(mix.get("novelty"), 0.0))
    r = max(0.0, _safe_float(mix.get("repair"), 0.0))
    s = p + n + r
    if s <= 1e-9:
        return {"priority": 0.1, "novelty": 0.1, "repair": 0.8}
    return {"priority": p / s, "novelty": n / s, "repair": r / s}


def _pick_target(
    ci: float,
    tension: float,
    entropy: float,
    decline_risk: float,
    entropy_floor: float,
) -> str:
    if ci < 0.25:
        return "ci"
    if decline_risk > 0.20:
        return "risk"
    if tension > 1.0:
        return "tension"
    if entropy < entropy_floor:
        return "entropy"
    return "ci"


def _dominant_cause(meta_causality: Dict[str, Any]) -> Tuple[str, float]:
    dominant = str(meta_causality.get("dominant_factor", "repair_mix"))
    top_edges = meta_causality.get("top_edges", [])
    if isinstance(top_edges, list) and top_edges:
        edge = top_edges[0] if isinstance(top_edges[0], dict) else {}
        source = str(edge.get("source", dominant))
        strength = _safe_float(edge.get("causality"), 0.3)
        return source, _clip(strength, 0.0, 1.0)
    return dominant, 0.3


def _initial_deltas(target: str, dominant_strength: float) -> Tuple[Dict[str, float], Dict[str, float], int, float, List[str]]:
    scale = _clip(0.05 + 0.25 * dominant_strength, 0.03, 0.20)
    reasoning: List[str] = [f"dominant_strength={dominant_strength:.4f}, impact_scale={scale:.4f}"]
    if target in {"risk", "tension", "drift"}:
        mix_delta = {"priority": -0.02 * scale / 0.1, "novelty": -0.03 * scale / 0.1, "repair": 0.05 * scale / 0.1}
        steering_delta = {"signal": -0.01 * scale / 0.1, "constraint": 0.02 * scale / 0.1, "delta": -0.01 * scale / 0.1}
        generation_step = 0
        risk_adjust = -0.10 * scale / 0.1
        reasoning.append("high-risk path selected: repair-up / novelty-down")
    elif target == "entropy":
        mix_delta = {"priority": 0.00, "novelty": 0.04 * scale / 0.1, "repair": -0.04 * scale / 0.1}
        steering_delta = {"signal": 0.02 * scale / 0.1, "constraint": -0.01 * scale / 0.1, "delta": 0.02 * scale / 0.1}
        generation_step = 0
        risk_adjust = -0.02 * scale / 0.1
        reasoning.append("entropy path selected: novelty-up / repair-down")
    else:  # ci
        mix_delta = {"priority": 0.04 * scale / 0.1, "novelty": 0.01 * scale / 0.1, "repair": -0.05 * scale / 0.1}
        steering_delta = {"signal": 0.02 * scale / 0.1, "constraint": 0.00, "delta": 0.01 * scale / 0.1}
        generation_step = 1
        risk_adjust = -0.03 * scale / 0.1
        reasoning.append("ci path selected: priority-up for growth")
    return mix_delta, steering_delta, generation_step, risk_adjust, reasoning


def build_causal_decision(
    meta_causality: Dict[str, Any],
    kernel: Dict[str, Any],
    ci_data: Dict[str, Any],
    lattice: Dict[str, Any],
    forecast: Dict[str, Any],
    navigation: Dict[str, Any],
    actuator: Dict[str, Any],
    autodrive: Dict[str, Any],
    judge: Dict[str, Any],
    metapolicy: Dict[str, Any],
    flow: Dict[str, Any],
    steering: Dict[str, Any],
    history: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    metrics = ci_data.get("metrics", {}) if isinstance(ci_data.get("metrics"), dict) else {}
    ci = _safe_float(ci_data.get("ci"), 0.0)

    lmetrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    tension = _safe_float(lmetrics.get("tension"), _safe_float(kernel.get("metrics", {}).get("tension"), 0.0))
    entropy = _safe_float(lmetrics.get("entropy"), _safe_float(kernel.get("metrics", {}).get("entropy"), 0.0))
    fsum = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}
    decline_risk = _safe_float(fsum.get("decline_risk"), _safe_float(kernel.get("metrics", {}).get("decline_risk"), 0.0))

    entropy_floor = _safe_float(kernel.get("entropy_floor"), 0.08)
    target_factor = _pick_target(ci, tension, entropy, decline_risk, entropy_floor)
    dominant_cause, dominant_strength = _dominant_cause(meta_causality)

    mix_before = autodrive.get("mix_after", {}) if isinstance(autodrive.get("mix_after"), dict) else {}
    if not mix_before:
        flow_ratio = flow.get("ratio", {}) if isinstance(flow.get("ratio"), dict) else {}
        mix_before = {
            "priority": _safe_float(flow_ratio.get("priority"), 0.0),
            "novelty": _safe_float(flow_ratio.get("novelty"), 0.0),
            "repair": _safe_float(flow_ratio.get("repair"), 1.0),
        }
    mix_before = _normalize_mix(mix_before)

    steer_before_raw = autodrive.get("steering_after", {}) if isinstance(autodrive.get("steering_after"), dict) else {}
    if steer_before_raw:
        steering_before = {
            "signal": _safe_float(steer_before_raw.get("signal_target"), 0.0),
            "constraint": _safe_float(steer_before_raw.get("constraint_target"), 0.0),
            "delta": _safe_float(steer_before_raw.get("delta_target"), 0.0),
        }
    else:
        d = steering.get("direction", {}) if isinstance(steering.get("direction"), dict) else {}
        steering_before = {
            "signal": _safe_float(d.get("signal"), 0.0),
            "constraint": _safe_float(d.get("constraint"), 0.0),
            "delta": _safe_float(d.get("delta"), 0.0),
        }

    generation_before = int(_safe_float(autodrive.get("generation_after"), _safe_float(actuator.get("generation_after"), 1)))
    mix_delta, steering_delta, generation_step, risk_adjust, reasoning = _initial_deltas(target_factor, dominant_strength)

    # Kernel constraints.
    modifiers = kernel.get("global_modifiers", {}) if isinstance(kernel.get("global_modifiers"), dict) else {}
    steering_cap = _safe_float(modifiers.get("steering_cap"), 0.07)
    novelty_min = _safe_float(modifiers.get("novelty_min"), 0.02)
    repair_min = _safe_float(modifiers.get("repair_min"), 0.5)
    generation_max_step = int(_safe_float(modifiers.get("generation_max_step"), 1))

    # Apply deltas to get after values.
    mix_after = {
        "priority": mix_before["priority"] + _safe_float(mix_delta["priority"]),
        "novelty": mix_before["novelty"] + _safe_float(mix_delta["novelty"]),
        "repair": mix_before["repair"] + _safe_float(mix_delta["repair"]),
    }
    mix_after = _normalize_mix(mix_after)

    # Invariant enforcement.
    constraints_passed = True
    if mix_after["novelty"] < novelty_min:
        mix_after["novelty"] = novelty_min
        constraints_passed = False
        reasoning.append(f"novelty_min applied ({novelty_min:.4f})")
    if mix_after["repair"] < repair_min:
        mix_after["repair"] = repair_min
        constraints_passed = False
        reasoning.append(f"repair_min applied ({repair_min:.4f})")
    mix_after = _normalize_mix(mix_after)

    steering_after = {
        "signal": steering_before["signal"] + _safe_float(steering_delta["signal"]),
        "constraint": steering_before["constraint"] + _safe_float(steering_delta["constraint"]),
        "delta": steering_before["delta"] + _safe_float(steering_delta["delta"]),
    }
    steer_sum = abs(steering_after["signal"]) + abs(steering_after["constraint"]) + abs(steering_after["delta"])
    if steer_sum > steering_cap:
        scale = steering_cap / max(steer_sum, 1e-9)
        steering_after = {k: v * scale for k, v in steering_after.items()}
        constraints_passed = False
        reasoning.append(f"steering_cap applied ({steering_cap:.4f})")

    if generation_step > generation_max_step:
        generation_step = generation_max_step
        constraints_passed = False
        reasoning.append(f"generation_max_step applied ({generation_max_step})")
    if generation_step < 0:
        generation_step = 0

    if decline_risk > 0.2:
        generation_step = 0
        reasoning.append("risk high: generation_step forced to 0")

    generation_after = generation_before + generation_step

    # Recompute actual deltas.
    mix_delta_actual = {
        "priority": round(mix_after["priority"] - mix_before["priority"], 4),
        "novelty": round(mix_after["novelty"] - mix_before["novelty"], 4),
        "repair": round(mix_after["repair"] - mix_before["repair"], 4),
    }
    steering_delta_actual = {
        "signal": round(steering_after["signal"] - steering_before["signal"], 4),
        "constraint": round(steering_after["constraint"] - steering_before["constraint"], 4),
        "delta": round(steering_after["delta"] - steering_before["delta"], 4),
    }

    policy_phase = str(metapolicy.get("policy_phase", ""))
    policy_adjustment_needed = bool(target_factor in {"risk", "tension"} and policy_phase not in {"RiskMitigation", "Consolidation"})

    decision_strength = _clip(
        0.4 * dominant_strength
        + 0.2 * abs(mix_delta_actual["repair"])
        + 0.2 * abs(steering_delta_actual["signal"])
        + 0.2 * (0.1 if constraints_passed else 0.0),
        0.0,
        1.0,
    )

    actions = [
        f"target_factor={target_factor} を優先改善",
        f"{dominant_cause} を支配因子として調整",
        f"mix: priority {mix_delta_actual['priority']:+.4f}, novelty {mix_delta_actual['novelty']:+.4f}, repair {mix_delta_actual['repair']:+.4f}",
        f"steering: signal {steering_delta_actual['signal']:+.4f}, constraint {steering_delta_actual['constraint']:+.4f}, delta {steering_delta_actual['delta']:+.4f}",
    ]
    if generation_step == 0:
        actions.append("generation は据え置き（安全制約優先）")
    else:
        actions.append(f"generation_step={generation_step} を適用")
    if policy_adjustment_needed:
        actions.append("Meta-Policy のリスク重み再調整を推奨")

    prev = history[-1] if history else {}
    prev_strength = _safe_float(prev.get("decision_strength"), 0.0)
    history_delta = round(decision_strength - prev_strength, 4)

    decision = {
        "timestamp": ts,
        "target_factor": target_factor,
        "dominant_cause": dominant_cause,
        "decision_vector": {
            "mix_before": {k: round(v, 4) for k, v in mix_before.items()},
            "mix_after": {k: round(v, 4) for k, v in mix_after.items()},
            "mix_delta": mix_delta_actual,
            "steering_before": {k: round(v, 4) for k, v in steering_before.items()},
            "steering_after": {k: round(v, 4) for k, v in steering_after.items()},
            "steering_delta": steering_delta_actual,
            "generation_before": generation_before,
            "generation_step": generation_step,
            "generation_after": generation_after,
            "risk_adjustment": round(risk_adjust, 4),
        },
        "decision_strength": round(decision_strength, 4),
        "reasoning": reasoning,
        "constraints_passed": constraints_passed,
        "policy_adjustment_needed": policy_adjustment_needed,
        "context": {
            "ci": round(ci, 4),
            "tension": round(tension, 4),
            "entropy": round(entropy, 4),
            "decline_risk": round(decline_risk, 4),
            "judge_level": str(judge.get("judge_level", {}).get("name", "")),
        },
    }

    action_plan = {
        "timestamp": ts,
        "target_factor": target_factor,
        "dominant_cause": dominant_cause,
        "actions": actions,
        "recommended_policy_adjustment": meta_causality.get("recommended_policy_adjustment", {}),
    }

    history_row = {
        "timestamp": ts,
        "target_factor": target_factor,
        "dominant_cause": dominant_cause,
        "decision_strength": round(decision_strength, 4),
        "decision_strength_delta": history_delta,
        "constraints_passed": constraints_passed,
        "policy_adjustment_needed": policy_adjustment_needed,
        "generation_step": generation_step,
        "mix_delta": mix_delta_actual,
        "steering_delta": steering_delta_actual,
    }
    return {"decision": decision, "action_plan": action_plan, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Causal-Decision engine.")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-alignment-kernel-json", default="no_stall/research/civilization_alignment_kernel.json")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--civilization-metapolicy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_causal_decision_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--output-action-plan-json", default="no_stall/research/civilization_causal_action_plan.json")
    args = parser.parse_args()

    meta_causality = _read_json(Path(args.civilization_meta_causality_json))
    kernel = _read_json(Path(args.civilization_alignment_kernel_json))
    ci_data = _read_json(Path(args.civilization_index_json))
    lattice = _read_json(Path(args.civilization_lattice_json))
    forecast = _read_json(Path(args.civilization_forecast_json))
    navigation = _read_json(Path(args.civilization_navigation_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    judge = _read_json(Path(args.civilization_judge_output_json))
    metapolicy = _read_json(Path(args.civilization_metapolicy_json))
    flow = _read_json(Path(args.insight_flow_profile_json))
    steering = _read_json(Path(args.insight_steering_profile_json))
    history = _read_jsonl(Path(args.history_jsonl))

    rows = build_causal_decision(
        meta_causality=meta_causality,
        kernel=kernel,
        ci_data=ci_data,
        lattice=lattice,
        forecast=forecast,
        navigation=navigation,
        actuator=actuator,
        autodrive=autodrive,
        judge=judge,
        metapolicy=metapolicy,
        flow=flow,
        steering=steering,
        history=history,
    )

    p_out = Path(args.output_json)
    p_act = Path(args.output_action_plan_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["decision"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_act.write_text(json.dumps(rows["action_plan"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_causal_decision_json={p_out}")
    print(f"civilization_causal_action_plan_json={p_act}")
    print(f"civilization_causal_decision_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
