"""Civilization Auto-Feedback engine (41st line)."""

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


def _feedback_phase(
    score_overall: float,
    executor_phase: str,
    kernel_passed: bool,
    fail_streak: int,
) -> str:
    if fail_streak >= 2:
        return "Reset"
    if executor_phase == "Recover" or not kernel_passed:
        return "Correct"
    if score_overall >= 0.5:
        return "Reinforce"
    return "Evaluate"


def _default_mix_adjust() -> Dict[str, float]:
    return {"priority": 0.0, "novelty": 0.0, "repair": 0.0}


def _default_steering_adjust() -> Dict[str, float]:
    return {"signal": 0.0, "constraint": 0.0, "delta": 0.0}


def build_autofeedback(
    meta_causality: Dict[str, Any],
    causal_decision: Dict[str, Any],
    multiagent_output: Dict[str, Any],
    autoexecutor_output: Dict[str, Any],
    history: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    # 37: Causality alignment
    top_edges = meta_causality.get("top_edges", []) if isinstance(meta_causality.get("top_edges"), list) else []
    top_edge = top_edges[0] if top_edges and isinstance(top_edges[0], dict) else {}
    causal_strength = _safe_float(top_edge.get("causality"), 0.0)
    causal_conf = _safe_float(top_edge.get("confidence"), 0.0)
    causality_alignment = _clip(0.6 * causal_strength + 0.4 * causal_conf, 0.0, 1.0)

    # 38: Decision quality
    decision_strength = _safe_float(causal_decision.get("decision_strength"), 0.0)
    constraints_passed = bool(causal_decision.get("constraints_passed", False))
    decision_quality = _clip(0.8 * decision_strength + (0.2 if constraints_passed else 0.0), 0.0, 1.0)

    # 39: Consensus stability
    conflict_level = _safe_float(multiagent_output.get("conflict_level"), 1.0)
    synthesis_score = _safe_float(multiagent_output.get("synthesis_score"), 0.0)
    consensus_stability = _clip(0.7 * (1.0 - conflict_level) + 0.3 * synthesis_score, 0.0, 1.0)

    # 40: Executor effectiveness
    kernel_status = autoexecutor_output.get("kernel_status", {}) if isinstance(autoexecutor_output.get("kernel_status"), dict) else {}
    kernel_passed = bool(kernel_status.get("passed", False))
    expected_ci_gain = _safe_float(autoexecutor_output.get("expected_ci_gain"), 0.0)
    executor_phase = str(autoexecutor_output.get("executor_phase", "Evaluate"))
    executor_effectiveness = _clip(
        0.5 * (1.0 if kernel_passed else 0.0)
        + 0.3 * _clip(expected_ci_gain, 0.0, 1.0)
        + 0.2 * (1.0 if executor_phase in {"Execute", "Reinforce"} else 0.2),
        0.0,
        1.0,
    )

    score_overall = _clip(
        0.35 * causality_alignment
        + 0.25 * decision_quality
        + 0.20 * consensus_stability
        + 0.20 * executor_effectiveness,
        0.0,
        1.0,
    )

    # fail streak
    prev = history[-5:]
    streak = 0
    for row in reversed(prev):
        if bool(row.get("kernel_passed", True)):
            break
        streak += 1
    if not kernel_passed:
        streak += 1
    fail_streak = streak

    phase = _feedback_phase(score_overall, executor_phase, kernel_passed, fail_streak)

    # Correction vector
    mix_adjust = _default_mix_adjust()
    steering_adjust = _default_steering_adjust()
    generation_adjust = 0.0
    if phase in {"Correct", "Reset"}:
        # pull back risky moves, push repair
        mix_adjust = {
            "priority": -0.03,
            "novelty": -0.04 if conflict_level > 0.5 else -0.02,
            "repair": 0.06,
        }
        generation_adjust = -1.0 if executor_phase in {"Recover", "Hold"} else 0.0
        steering_adjust = {"signal": -0.01, "constraint": 0.01, "delta": -0.01}
    elif phase == "Reinforce":
        mix_adjust = {"priority": 0.02, "novelty": 0.01, "repair": -0.03}
        generation_adjust = 1.0 if expected_ci_gain > 0.05 else 0.0
        steering_adjust = {"signal": 0.01, "constraint": 0.0, "delta": 0.01}

    if phase == "Reset":
        mix_adjust = {"priority": 0.0, "novelty": -0.08, "repair": 0.08}
        generation_adjust = 0.0
        steering_adjust = {"signal": 0.0, "constraint": 0.0, "delta": 0.0}

    # Guard clamps
    for k in list(mix_adjust.keys()):
        mix_adjust[k] = round(_clip(_safe_float(mix_adjust[k]), -0.25, 0.25), 4)
    generation_adjust = round(_clip(generation_adjust, -1.0, 1.0), 4)
    for k in list(steering_adjust.keys()):
        steering_adjust[k] = round(_clip(_safe_float(steering_adjust[k]), -0.05, 0.05), 4)

    reinforcement_signal = _clip(score_overall * decision_strength, 0.0, 1.0)
    requires_reset = phase == "Reset"

    expected_ci_shift_next = _clip(
        0.45 * score_overall
        + 0.25 * reinforcement_signal
        - 0.20 * conflict_level
        + 0.10 * (0.0 if phase == "Reset" else 1.0),
        -1.0,
        1.0,
    )

    weights = {
        "causality": round(causality_alignment, 4),
        "decision": round(decision_quality, 4),
        "consensus": round(consensus_stability, 4),
        "execution": round(executor_effectiveness, 4),
    }

    output = {
        "timestamp": ts,
        "feedback_phase": phase,
        "score_overall": round(score_overall, 4),
        "feedback_weights": weights,
        "correction_vector": {
            "mix_adjust": mix_adjust,
            "generation_adjust": generation_adjust,
            "steering_adjust": steering_adjust,
        },
        "reinforcement_signal": round(reinforcement_signal, 4),
        "requires_reset": requires_reset,
        "expected_ci_shift_next": round(expected_ci_shift_next, 4),
        "kernel_passed": kernel_passed,
        "kernel_fail_streak": fail_streak,
        "source_snapshot": {
            "decision_strength": round(decision_strength, 4),
            "conflict_level": round(conflict_level, 4),
            "synthesis_score": round(synthesis_score, 4),
            "executor_phase": executor_phase,
            "expected_ci_gain": round(expected_ci_gain, 4),
        },
    }

    history_row = {
        "timestamp": ts,
        "feedback_phase": phase,
        "score_overall": round(score_overall, 4),
        "kernel_passed": kernel_passed,
        "kernel_fail_streak": fail_streak,
        "reinforcement_signal": round(reinforcement_signal, 4),
        "requires_reset": requires_reset,
        "expected_ci_shift_next": round(expected_ci_shift_next, 4),
        "conflict_level": round(conflict_level, 4),
    }
    return {"output": output, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Auto-Feedback engine.")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-causal-decision-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--civilization-multiagent-output-json", default="no_stall/research/civilization_multiagent_output.json")
    parser.add_argument("--civilization-autoexecutor-output-json", default="no_stall/research/civilization_autoexecutor_output.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_autofeedback_output.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_autofeedback_history.jsonl")
    args = parser.parse_args()

    meta_causality = _read_json(Path(args.civilization_meta_causality_json))
    causal_decision = _read_json(Path(args.civilization_causal_decision_json))
    multiagent = _read_json(Path(args.civilization_multiagent_output_json))
    autoexecutor = _read_json(Path(args.civilization_autoexecutor_output_json))
    history = _read_jsonl(Path(args.history_jsonl))

    rows = build_autofeedback(
        meta_causality=meta_causality,
        causal_decision=causal_decision,
        multiagent_output=multiagent,
        autoexecutor_output=autoexecutor,
        history=history,
    )

    p_out = Path(args.output_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_autofeedback_output_json={p_out}")
    print(f"civilization_autofeedback_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
