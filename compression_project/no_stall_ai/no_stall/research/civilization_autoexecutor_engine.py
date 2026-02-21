"""Civilization Auto-Executor engine (40th line)."""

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


def _normalize_mix(mix: Dict[str, float]) -> Dict[str, float]:
    p = max(0.0, _safe_float(mix.get("priority"), 0.0))
    n = max(0.0, _safe_float(mix.get("novelty"), 0.0))
    r = max(0.0, _safe_float(mix.get("repair"), 0.0))
    s = p + n + r
    if s <= 1e-9:
        return {"priority": 0.1, "novelty": 0.1, "repair": 0.8}
    return {"priority": p / s, "novelty": n / s, "repair": r / s}


def _phase_from_scores(conflict_level: float, decision_strength: float, synthesis_score: float, kernel_fail: bool) -> str:
    if kernel_fail:
        return "Recover"
    if conflict_level >= 0.8:
        return "Stabilize"
    if decision_strength < 0.2:
        return "Evaluate"
    if synthesis_score > 0.5:
        return "Execute"
    return "Hold"


def _autonomy_level(synthesis_score: float, decision_strength: float, kernel_fail: bool) -> int:
    if synthesis_score < 0.3:
        return 1
    if kernel_fail:
        return 2
    if decision_strength < 0.25:
        return 2
    if synthesis_score >= 0.8:
        return 5
    if synthesis_score >= 0.65:
        return 4
    if synthesis_score >= 0.5:
        return 3
    return 2


def build_autoexecutor(
    meta_causality: Dict[str, Any],
    causal_decision: Dict[str, Any],
    multiagent_out: Dict[str, Any],
    kernel: Dict[str, Any],
    metapolicy: Dict[str, Any],
    history: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    synthesis_score = _safe_float(multiagent_out.get("synthesis_score"), 0.0)
    conflict_level = _safe_float(multiagent_out.get("conflict_level"), 1.0)
    kernel_passed_from_multi = bool(multiagent_out.get("kernel_passed", False))
    decision_strength = _safe_float(causal_decision.get("decision_strength"), 0.0)

    k_inv = kernel.get("invariants", {}) if isinstance(kernel.get("invariants"), dict) else {}
    fail_keys = [k for k, v in k_inv.items() if str(v) == "FAIL"]
    warn_keys = [k for k, v in k_inv.items() if str(v) == "WARN"]
    kernel_fail = len(fail_keys) > 0 or not kernel_passed_from_multi

    phase = _phase_from_scores(conflict_level, decision_strength, synthesis_score, kernel_fail)
    autonomy = _autonomy_level(synthesis_score, decision_strength, kernel_fail)

    synth = multiagent_out.get("synthesized_action", {}) if isinstance(multiagent_out.get("synthesized_action"), dict) else {}
    mix_before = synth.get("mix_before", {}) if isinstance(synth.get("mix_before"), dict) else {}
    mix_delta = synth.get("mix_delta", {}) if isinstance(synth.get("mix_delta"), dict) else {}
    steering_delta = synth.get("steering_delta", {}) if isinstance(synth.get("steering_delta"), dict) else {}
    generation_step = int(_safe_float(synth.get("generation_step"), 0))
    risk_modulation = _safe_float(synth.get("risk_modulation"), 0.0)

    mix_before = _normalize_mix(
        {
            "priority": _safe_float(mix_before.get("priority"), 0.0),
            "novelty": _safe_float(mix_before.get("novelty"), 0.0),
            "repair": _safe_float(mix_before.get("repair"), 1.0),
        }
    )
    mix_after = _normalize_mix(
        {
            "priority": mix_before["priority"] + _safe_float(mix_delta.get("priority"), 0.0),
            "novelty": mix_before["novelty"] + _safe_float(mix_delta.get("novelty"), 0.0),
            "repair": mix_before["repair"] + _safe_float(mix_delta.get("repair"), 0.0),
        }
    )
    mix_delta = {
        "priority": mix_after["priority"] - mix_before["priority"],
        "novelty": mix_after["novelty"] - mix_before["novelty"],
        "repair": mix_after["repair"] - mix_before["repair"],
    }

    modifiers = kernel.get("global_modifiers", {}) if isinstance(kernel.get("global_modifiers"), dict) else {}
    steering_cap = _safe_float(modifiers.get("steering_cap"), 0.07)
    novelty_min = _safe_float(modifiers.get("novelty_min"), 0.02)
    repair_min = _safe_float(modifiers.get("repair_min"), 0.5)
    generation_max_step = int(_safe_float(modifiers.get("generation_max_step"), 1))

    # Executor mix from consensus + decision strength
    nav_w = _clip(0.2 + 0.5 * synthesis_score, 0.0, 1.0)
    ins_w = _clip(0.1 + 0.4 * decision_strength, 0.0, 1.0)
    gen_w = _clip(0.1 + 0.3 * (1.0 - conflict_level), 0.0, 1.0)
    st_w = _clip(0.2 + 0.5 * (1.0 - conflict_level), 0.0, 1.0)
    ssum = nav_w + ins_w + gen_w + st_w
    executor_mix_before = {
        "navigation": round(nav_w / ssum, 4),
        "insight": round(ins_w / ssum, 4),
        "generation": round(gen_w / ssum, 4),
        "stability": round(st_w / ssum, 4),
    }
    executor_mix_after = dict(executor_mix_before)

    # Pre-guard clamping
    for k in ("priority", "novelty", "repair"):
        mix_delta[k] = _clip(_safe_float(mix_delta[k]), -0.25, 0.25)
    steering_delta = {
        "signal": _clip(_safe_float(steering_delta.get("signal"), 0.0), -0.05, 0.05),
        "constraint": _clip(_safe_float(steering_delta.get("constraint"), 0.0), -0.05, 0.05),
        "delta": _clip(_safe_float(steering_delta.get("delta"), 0.0), -0.05, 0.05),
    }
    generation_step = int(_clip(generation_step, -2, 2))

    reasoning: List[str] = [
        f"phase={phase}",
        f"synthesis_score={synthesis_score:.4f}",
        f"conflict_level={conflict_level:.4f}",
        f"decision_strength={decision_strength:.4f}",
    ]

    # Kernel hard gate.
    invoke_recovery = False
    if kernel_fail:
        invoke_recovery = True
        phase = "Recover"
        mix_after = _normalize_mix({"priority": 0.0, "novelty": 0.0, "repair": 1.0})
        mix_delta = {
            "priority": mix_after["priority"] - mix_before["priority"],
            "novelty": mix_after["novelty"] - mix_before["novelty"],
            "repair": mix_after["repair"] - mix_before["repair"],
        }
        steering_delta = {"signal": 0.0, "constraint": 0.0, "delta": 0.0}
        generation_step = 0
        risk_modulation = _clip(risk_modulation - 0.15, -1.0, 1.0)
        reasoning.append("kernel_fail detected: forced Recover mode")

    # Invariant clamps after action.
    if mix_after["novelty"] < novelty_min:
        mix_after["novelty"] = novelty_min
    if mix_after["repair"] < repair_min:
        mix_after["repair"] = repair_min
    mix_after = _normalize_mix(mix_after)
    mix_delta = {
        "priority": round(mix_after["priority"] - mix_before["priority"], 4),
        "novelty": round(mix_after["novelty"] - mix_before["novelty"], 4),
        "repair": round(mix_after["repair"] - mix_before["repair"], 4),
    }

    steer_sum = abs(steering_delta["signal"]) + abs(steering_delta["constraint"]) + abs(steering_delta["delta"])
    if steer_sum > steering_cap and steer_sum > 0:
        scale = steering_cap / steer_sum
        steering_delta = {k: round(v * scale, 4) for k, v in steering_delta.items()}
        reasoning.append("steering_cap applied")
    else:
        steering_delta = {k: round(v, 4) for k, v in steering_delta.items()}

    if abs(generation_step) > generation_max_step:
        generation_step = int(_clip(generation_step, -generation_max_step, generation_max_step))
        reasoning.append("generation_max_step applied")

    # Post guard
    expected_ci_gain = _clip(
        0.45 * synthesis_score
        + 0.35 * decision_strength
        - 0.25 * conflict_level
        + 0.10 * _safe_float(meta_causality.get("summary", {}).get("edge_count"), 0.0) / 100.0,
        -1.0,
        1.0,
    )
    if expected_ci_gain < 0:
        phase = "Hold"
        generation_step = 0
        steering_delta = {"signal": 0.0, "constraint": 0.0, "delta": 0.0}
        reasoning.append("expected_ci_gain negative: switched to Hold")
    if autonomy < 2:
        generation_step = 0
        reasoning.append("autonomy_level<2: action suppressed")

    risk_level = "Low"
    if kernel_fail or conflict_level > 0.8:
        risk_level = "High"
    elif conflict_level > 0.5 or len(warn_keys) > 0:
        risk_level = "Mid"

    # Policy hook
    policy_targets = metapolicy.get("policy_targets", {}) if isinstance(metapolicy.get("policy_targets"), dict) else {}
    policy_bias = {
        "ci_target": round(_safe_float(policy_targets.get("ci_target"), 0.0), 4),
        "policy_phase": str(metapolicy.get("policy_phase", "")),
    }

    actions = {
        "adjust_mix": mix_delta,
        "adjust_generation": generation_step,
        "adjust_steering": steering_delta,
        "apply_policy_bias": policy_bias,
        "invoke_recovery": invoke_recovery,
    }

    output = {
        "timestamp": ts,
        "executor_phase": phase,
        "executor_mix_before": executor_mix_before,
        "executor_mix_after": executor_mix_after,
        "executor_actions": actions,
        "risk_level": risk_level,
        "kernel_status": {
            "passed": not kernel_fail,
            "warnings": warn_keys,
            "failures": fail_keys,
        },
        "expected_ci_gain": round(expected_ci_gain, 4),
        "autonomy_level": autonomy,
    }

    history_row = {
        "timestamp": ts,
        "executor_phase": phase,
        "risk_level": risk_level,
        "expected_ci_gain": round(expected_ci_gain, 4),
        "autonomy_level": autonomy,
        "kernel_passed": not kernel_fail,
        "generation_step": generation_step,
        "mix_delta": mix_delta,
        "steering_delta": steering_delta,
    }
    return {"output": output, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Auto-Executor engine.")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-causal-decision-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--civilization-multiagent-consensus-json", default="no_stall/research/civilization_multiagent_consensus.json")
    parser.add_argument("--civilization-multiagent-output-json", default="no_stall/research/civilization_multiagent_output.json")
    parser.add_argument("--civilization-alignment-kernel-json", default="no_stall/research/civilization_alignment_kernel.json")
    parser.add_argument("--civilization-metapolicy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_autoexecutor_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_autoexecutor_output.json")
    args = parser.parse_args()

    meta_causality = _read_json(Path(args.civilization_meta_causality_json))
    causal_decision = _read_json(Path(args.civilization_causal_decision_json))
    multiagent_consensus = _read_json(Path(args.civilization_multiagent_consensus_json))
    multiagent_output = _read_json(Path(args.civilization_multiagent_output_json))
    if isinstance(multiagent_output, dict) and isinstance(multiagent_consensus, dict):
        multiagent_output = dict(multiagent_output)
        multiagent_output["consensus"] = multiagent_consensus
    kernel = _read_json(Path(args.civilization_alignment_kernel_json))
    metapolicy = _read_json(Path(args.civilization_metapolicy_json))
    history = _read_jsonl(Path(args.history_jsonl))

    rows = build_autoexecutor(
        meta_causality=meta_causality,
        causal_decision=causal_decision,
        multiagent_out=multiagent_output,
        kernel=kernel,
        metapolicy=metapolicy,
        history=history,
    )

    p_out = Path(args.output_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_autoexecutor_output_json={p_out}")
    print(f"civilization_autoexecutor_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
