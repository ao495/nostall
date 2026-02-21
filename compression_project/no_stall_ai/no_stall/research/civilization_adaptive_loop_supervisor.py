"""Civilization Adaptive-Loop Supervisor engine (42nd line)."""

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


def _phase(score: float) -> str:
    if score >= 0.75:
        return "Stable"
    if score >= 0.50:
        return "Adaptive"
    if score >= 0.25:
        return "Corrective"
    return "Critical"


def _normalize_mix(mix: Dict[str, float]) -> Dict[str, float]:
    p = max(0.0, _safe_float(mix.get("priority"), 0.0))
    n = max(0.0, _safe_float(mix.get("novelty"), 0.0))
    r = max(0.0, _safe_float(mix.get("repair"), 0.0))
    s = p + n + r
    if s <= 1e-9:
        return {"priority": 0.1, "novelty": 0.1, "repair": 0.8}
    return {"priority": p / s, "novelty": n / s, "repair": r / s}


def _avg(vals: List[float], d: float = 0.0) -> float:
    if not vals:
        return d
    return sum(vals) / len(vals)


def build_adaptive_loop(
    autodrive: Dict[str, Any],
    judge: Dict[str, Any],
    metasupervisor: Dict[str, Any],
    metapolicy: Dict[str, Any],
    orchestrator: Dict[str, Any],
    kernel: Dict[str, Any],
    meta_causality: Dict[str, Any],
    causal_decision: Dict[str, Any],
    multiagent: Dict[str, Any],
    autoexecutor: Dict[str, Any],
    autofeedback: Dict[str, Any],
    history: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    # decision quality
    decision_quality = _clip(
        0.65 * _safe_float(causal_decision.get("decision_strength"), 0.0)
        + 0.35 * (1.0 if bool(causal_decision.get("constraints_passed", False)) else 0.0),
        0.0,
        1.0,
    )

    # causality consistency
    top_edges = meta_causality.get("top_edges", []) if isinstance(meta_causality.get("top_edges"), list) else []
    top = top_edges[0] if top_edges and isinstance(top_edges[0], dict) else {}
    causality_consistency = _clip(
        0.6 * _safe_float(top.get("causality"), 0.0)
        + 0.4 * _safe_float(top.get("confidence"), 0.0),
        0.0,
        1.0,
    )

    # execution safety
    kernel_status = autoexecutor.get("kernel_status", {}) if isinstance(autoexecutor.get("kernel_status"), dict) else {}
    executor_kernel_pass = bool(kernel_status.get("passed", False))
    risk_level = str(autoexecutor.get("risk_level", "High"))
    risk_score = 1.0 if risk_level == "Low" else (0.6 if risk_level == "Mid" else 0.2)
    execution_safety = _clip(
        0.6 * (1.0 if executor_kernel_pass else 0.0)
        + 0.4 * risk_score,
        0.0,
        1.0,
    )

    # consensus stability
    consensus_stability = _clip(
        0.55 * (1.0 - _safe_float(multiagent.get("conflict_level"), 1.0))
        + 0.45 * _safe_float(multiagent.get("synthesis_score"), 0.0),
        0.0,
        1.0,
    )

    # kernel integrity
    inv = kernel.get("invariants", {}) if isinstance(kernel.get("invariants"), dict) else {}
    fail_count = sum(1 for v in inv.values() if str(v) == "FAIL")
    warn_count = sum(1 for v in inv.values() if str(v) == "WARN")
    kernel_integrity = _clip(1.0 - 0.2 * fail_count - 0.05 * warn_count, 0.0, 1.0)

    homeostasis_score = _clip(
        0.25 * decision_quality
        + 0.25 * causality_consistency
        + 0.20 * execution_safety
        + 0.15 * consensus_stability
        + 0.15 * kernel_integrity,
        0.0,
        1.0,
    )
    loop_phase = _phase(homeostasis_score)

    # trend from recent history + current
    trend_components: List[float] = []
    for row in history[-2:]:
        trend_components.append(_safe_float(row.get("expected_ci_shift_next"), 0.0))
        trend_components.append(_safe_float(row.get("score_overall"), 0.0))
    trend_components.append(_safe_float(autofeedback.get("expected_ci_shift_next"), 0.0))
    trend_components.append(_safe_float(causal_decision.get("decision_strength"), 0.0))
    trend_components.append(1.0 - _safe_float(multiagent.get("conflict_level"), 1.0))
    trend_rate = _avg(trend_components, 0.0)
    improving = trend_rate >= 0.0

    # global adjust vector (integrated controls)
    fb_corr = autofeedback.get("correction_vector", {}) if isinstance(autofeedback.get("correction_vector"), dict) else {}
    fb_mix = fb_corr.get("mix_adjust", {}) if isinstance(fb_corr.get("mix_adjust"), dict) else {}
    fb_st = fb_corr.get("steering_adjust", {}) if isinstance(fb_corr.get("steering_adjust"), dict) else {}
    fb_gen = _safe_float(fb_corr.get("generation_adjust"), 0.0)

    ex_actions = autoexecutor.get("executor_actions", {}) if isinstance(autoexecutor.get("executor_actions"), dict) else {}
    ex_mix = ex_actions.get("adjust_mix", {}) if isinstance(ex_actions.get("adjust_mix"), dict) else {}
    ex_st = ex_actions.get("adjust_steering", {}) if isinstance(ex_actions.get("adjust_steering"), dict) else {}
    ex_gen = _safe_float(ex_actions.get("adjust_generation"), 0.0)

    decision_vec = causal_decision.get("decision_vector", {}) if isinstance(causal_decision.get("decision_vector"), dict) else {}
    d_mix = decision_vec.get("mix_delta", {}) if isinstance(decision_vec.get("mix_delta"), dict) else {}
    d_st = decision_vec.get("steering_delta", {}) if isinstance(decision_vec.get("steering_delta"), dict) else {}
    d_gen = _safe_float(decision_vec.get("generation_step"), 0.0)

    conflict = _safe_float(multiagent.get("conflict_level"), 1.0)
    kernel_fail = not executor_kernel_pass
    decision_low = _safe_float(causal_decision.get("decision_strength"), 0.0) < 0.3

    mix_adjust = {
        "priority": 0.35 * _safe_float(d_mix.get("priority"), 0.0) + 0.35 * _safe_float(ex_mix.get("priority"), 0.0) + 0.30 * _safe_float(fb_mix.get("priority"), 0.0),
        "novelty": 0.35 * _safe_float(d_mix.get("novelty"), 0.0) + 0.35 * _safe_float(ex_mix.get("novelty"), 0.0) + 0.30 * _safe_float(fb_mix.get("novelty"), 0.0),
        "repair": 0.35 * _safe_float(d_mix.get("repair"), 0.0) + 0.35 * _safe_float(ex_mix.get("repair"), 0.0) + 0.30 * _safe_float(fb_mix.get("repair"), 0.0),
    }
    if conflict > 0.7:
        mix_adjust["novelty"] -= 0.03
    if kernel_fail:
        mix_adjust["repair"] += 0.06
    if decision_low:
        mix_adjust["priority"] += 0.04

    steering_adjust = {
        "signal": 0.4 * _safe_float(d_st.get("signal"), 0.0) + 0.4 * _safe_float(ex_st.get("signal"), 0.0) + 0.2 * _safe_float(fb_st.get("signal"), 0.0),
        "constraint": 0.4 * _safe_float(d_st.get("constraint"), 0.0) + 0.4 * _safe_float(ex_st.get("constraint"), 0.0) + 0.2 * _safe_float(fb_st.get("constraint"), 0.0),
        "delta": 0.4 * _safe_float(d_st.get("delta"), 0.0) + 0.4 * _safe_float(ex_st.get("delta"), 0.0) + 0.2 * _safe_float(fb_st.get("delta"), 0.0),
    }

    generation_adjust = 0.35 * d_gen + 0.35 * ex_gen + 0.30 * fb_gen
    if autoexecutor.get("executor_phase") == "Recover":
        generation_adjust -= 1.0
    generation_adjust = _clip(generation_adjust, -1.0, 1.0)

    # risk limit adjustment
    base_risk_limit = _safe_float(orchestrator.get("global_directives", {}).get("risk_limit"), 0.35)
    if kernel_fail:
        risk_limit = base_risk_limit - 0.10
    elif risk_level == "High":
        risk_limit = base_risk_limit - 0.06
    elif conflict > 0.6:
        risk_limit = base_risk_limit - 0.03
    else:
        risk_limit = base_risk_limit + 0.01
    risk_limit = _clip(risk_limit, 0.1, 0.8)

    # clamps
    for k in list(mix_adjust.keys()):
        mix_adjust[k] = round(_clip(_safe_float(mix_adjust[k]), -0.25, 0.25), 4)
    for k in list(steering_adjust.keys()):
        steering_adjust[k] = round(_clip(_safe_float(steering_adjust[k]), -0.05, 0.05), 4)
    generation_adjust = round(_clip(generation_adjust, -1.0, 1.0), 4)

    # safety hooks
    kernel_fail_streak = int(_safe_float(autofeedback.get("kernel_fail_streak"), 0.0))
    requires_kernel_repair = kernel_fail_streak > 1
    policy_window = int(_safe_float(metapolicy.get("policy_window"), 30))
    requires_policy_shift = bool(policy_window > 50 and homeostasis_score < 0.5)
    requires_executor_throttle = bool(risk_level == "High")

    # predictions
    ci_next = _clip(
        _safe_float(autoexecutor.get("expected_ci_gain"), 0.0) * 0.5
        + _safe_float(autofeedback.get("expected_ci_shift_next"), 0.0) * 0.5
        + trend_rate * 0.1,
        -1.0,
        1.0,
    )
    pred_risk = _clip(1.0 - homeostasis_score + 0.2 * conflict, 0.0, 1.0)
    expected_mode = "Recover" if requires_kernel_repair else ("Adaptive" if homeostasis_score < 0.75 else "Stable")

    output = {
        "timestamp": ts,
        "loop_phase": loop_phase,
        "homeostasis_score": round(homeostasis_score, 4),
        "cycle_health": {
            "decision": round(decision_quality, 4),
            "execution": round(execution_safety, 4),
            "causality": round(causality_consistency, 4),
            "alignment": round(kernel_integrity, 4),
            "consensus": round(consensus_stability, 4),
        },
        "cycle_trend": {
            "improving": improving,
            "rate": round(trend_rate, 4),
        },
        "global_adjust_vector": {
            "mix": mix_adjust,
            "generation": generation_adjust,
            "steering": steering_adjust,
            "risk_limit": round(risk_limit, 4),
        },
        "prediction": {
            "ci_next": round(ci_next, 4),
            "risk": round(pred_risk, 4),
            "expected_mode": expected_mode,
        },
        "requires_kernel_repair": requires_kernel_repair,
        "requires_policy_shift": requires_policy_shift,
        "requires_executor_throttle": requires_executor_throttle,
    }

    history_row = {
        "timestamp": ts,
        "loop_phase": loop_phase,
        "homeostasis_score": round(homeostasis_score, 4),
        "trend_rate": round(trend_rate, 4),
        "ci_next": round(ci_next, 4),
        "risk": round(pred_risk, 4),
        "requires_kernel_repair": requires_kernel_repair,
        "requires_policy_shift": requires_policy_shift,
        "requires_executor_throttle": requires_executor_throttle,
    }
    return {"output": output, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Adaptive-Loop Supervisor engine.")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--civilization-metasupervisor-output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--civilization-metapolicy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--civilization-policy-orchestrator-json", default="no_stall/research/civilization_policy_orchestrator.json")
    parser.add_argument("--civilization-alignment-kernel-json", default="no_stall/research/civilization_alignment_kernel.json")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-causal-decision-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--civilization-multiagent-output-json", default="no_stall/research/civilization_multiagent_output.json")
    parser.add_argument("--civilization-autoexecutor-output-json", default="no_stall/research/civilization_autoexecutor_output.json")
    parser.add_argument("--civilization-autofeedback-output-json", default="no_stall/research/civilization_autofeedback_output.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_adaptive_loop_output.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_adaptive_loop_history.jsonl")
    args = parser.parse_args()

    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    judge = _read_json(Path(args.civilization_judge_output_json))
    metasupervisor = _read_json(Path(args.civilization_metasupervisor_output_json))
    metapolicy = _read_json(Path(args.civilization_metapolicy_json))
    orchestrator = _read_json(Path(args.civilization_policy_orchestrator_json))
    kernel = _read_json(Path(args.civilization_alignment_kernel_json))
    meta_causality = _read_json(Path(args.civilization_meta_causality_json))
    causal_decision = _read_json(Path(args.civilization_causal_decision_json))
    multiagent = _read_json(Path(args.civilization_multiagent_output_json))
    autoexecutor = _read_json(Path(args.civilization_autoexecutor_output_json))
    autofeedback = _read_json(Path(args.civilization_autofeedback_output_json))
    history = _read_jsonl(Path(args.history_jsonl))

    rows = build_adaptive_loop(
        autodrive=autodrive,
        judge=judge,
        metasupervisor=metasupervisor,
        metapolicy=metapolicy,
        orchestrator=orchestrator,
        kernel=kernel,
        meta_causality=meta_causality,
        causal_decision=causal_decision,
        multiagent=multiagent,
        autoexecutor=autoexecutor,
        autofeedback=autofeedback,
        history=history,
    )

    p_out = Path(args.output_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_adaptive_loop_output_json={p_out}")
    print(f"civilization_adaptive_loop_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
