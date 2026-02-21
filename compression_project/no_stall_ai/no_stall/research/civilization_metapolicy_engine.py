"""Civilization Meta-Policy Engine (34th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from math import floor
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _warn(flags: List[str], key: str) -> float:
    return 0.2 if key in flags else 0.0


def _phase_map(meta_phase: str) -> str:
    m = str(meta_phase)
    if m == "Exploration":
        return "Exploration"
    if m == "Consolidation":
        return "Consolidation"
    if m == "Optimization":
        return "Optimization"
    if m == "Expansion":
        return "Expansion"
    return "RiskMitigation"


def _policy_directives(phase: str, targets: Dict[str, Any], constraints: Dict[str, Any]) -> List[str]:
    directives: List[str] = []
    if phase in {"RiskMitigation", "Consolidation"}:
        directives.append("次の30サイクルは repair 主体で安定性を確保せよ。")
    if phase in {"Exploration", "Expansion"}:
        directives.append("novelty と priority の比率を段階的に引き上げよ。")
    directives.append("steering の delta を +signal 方向に誘導せよ。")
    directives.append(
        f"generation の成長は {constraints['max_generation_shift']} 以内に抑えよ。"
    )
    directives.append("drift が 0.15 を超えた場合、強制 Stabilizer を発動せよ。")
    directives.append(
        f"CI target={targets['ci_target']:.4f}, drift target={targets['drift_target']:.4f} を目標とせよ。"
    )
    return directives


def build_metapolicy(
    metasupervisor: Dict[str, Any],
    judge: Dict[str, Any],
    autodrive: Dict[str, Any],
    actuator: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    meta_phase_raw = str(metasupervisor.get("meta_phase", "RiskMitigation"))
    policy_phase = _phase_map(meta_phase_raw)
    confidence = _clip(_safe_float(metasupervisor.get("meta_confidence_score"), 0.0), 0.0, 1.0)
    policy_window = int(floor(30 + 70 * confidence))

    trend = metasupervisor.get("trend_snapshot", {}) if isinstance(metasupervisor.get("trend_snapshot"), dict) else {}
    ci_current = _safe_float(trend.get("ci_current"), _safe_float(autodrive.get("ci"), 0.0))
    drift_current = _safe_float(trend.get("drift_instability"), 0.0)

    lattice_center = (
        metasupervisor.get("long_term_bias", {}).get("steering", {})
        if isinstance(metasupervisor.get("long_term_bias"), dict)
        else {}
    )
    signal_target = _safe_float(lattice_center.get("signal"), 0.0)
    constraint_target = _safe_float(lattice_center.get("constraint"), 0.0)
    delta_target = _safe_float(lattice_center.get("delta"), 0.0)

    ci_target = _clip(ci_current + confidence * 0.15, 0.0, 1.0)
    drift_target = _clip(max(0.0, drift_current - 0.05 * confidence), 0.0, 1.0)

    p_target = _clip(0.10 * confidence, 0.0, 1.0)
    n_target = _clip(0.30 * confidence, 0.0, 1.0)
    r_target = _clip(1.0 - (p_target + n_target), 0.0, 1.0)
    s = p_target + n_target + r_target
    if s > 1e-9:
        p_target, n_target, r_target = p_target / s, n_target / s, r_target / s

    generation_current = int(_safe_float(autodrive.get("generation_after"), _safe_float(actuator.get("generation_after"), 1.0)))
    generation_target = generation_current + 1

    warnings = metasupervisor.get("warnings", []) if isinstance(metasupervisor.get("warnings"), list) else []
    judge_risks = judge.get("risk_factors", []) if isinstance(judge.get("risk_factors"), list) else []
    all_warnings = list(dict.fromkeys([*warnings, *judge_risks]))

    risk_weight = {
        "drift": round(1.0 + _warn(all_warnings, "drift_instability_high") + _warn(all_warnings, "drift_instability"), 4),
        "entropy": round(1.0 + _warn(all_warnings, "entropy_high"), 4),
        "nonlinear": round(1.0 + _warn(all_warnings, "nonlinear_event"), 4),
    }

    constraints = {
        "max_mix_shift": 0.15,
        "max_steering_shift": 0.05,
        "max_generation_shift": 1,
        "risk_weight": risk_weight,
    }

    # Safety clamps by policy constraints.
    p_target = _clip(p_target, 0.0, 1.0)
    n_target = _clip(n_target, 0.0, 1.0)
    r_target = _clip(r_target, 0.0, 1.0)
    signal_target = _clip(signal_target, -constraints["max_steering_shift"], constraints["max_steering_shift"])
    constraint_target = _clip(constraint_target, -constraints["max_steering_shift"], constraints["max_steering_shift"])
    delta_target = _clip(delta_target, -constraints["max_steering_shift"], constraints["max_steering_shift"])
    generation_target = generation_current + int(_clip(generation_target - generation_current, -constraints["max_generation_shift"], constraints["max_generation_shift"]))

    targets = {
        "ci_target": round(ci_target, 4),
        "drift_target": round(drift_target, 4),
        "insight_mix_target": {
            "priority": round(p_target, 4),
            "novelty": round(n_target, 4),
            "repair": round(r_target, 4),
        },
        "steering_target": {
            "signal": round(signal_target, 4),
            "constraint": round(constraint_target, 4),
            "delta": round(delta_target, 4),
        },
        "generation_plan": {
            "target_generation": int(generation_target),
            "reason": "upgrade after stabilization window",
        },
    }

    rationale = (
        f"meta_phase={meta_phase_raw}, confidence={confidence:.4f}, "
        f"ci_current={ci_current:.4f}, drift_current={drift_current:.4f}"
    )
    directives = _policy_directives(policy_phase, targets, constraints)

    output = {
        "timestamp": ts,
        "policy_phase": policy_phase,
        "policy_window": policy_window,
        "policy_targets": targets,
        "policy_rationale": rationale,
        "policy_constraints": constraints,
        "policy_directives": directives,
        "meta_confidence_score": round(confidence, 4),
        "warnings": all_warnings[:10],
    }
    summary = {
        "policy_phase": policy_phase,
        "policy_window": policy_window,
        "ci_target": targets["ci_target"],
        "drift_target": targets["drift_target"],
        "insight_mix_target": targets["insight_mix_target"],
        "steering_target": targets["steering_target"],
        "generation_target": targets["generation_plan"]["target_generation"],
        "meta_confidence_score": round(confidence, 4),
        "warnings": all_warnings[:10],
    }
    history = {
        "timestamp": ts,
        "policy_phase": policy_phase,
        "policy_window": policy_window,
        "ci_target": targets["ci_target"],
        "drift_target": targets["drift_target"],
        "meta_confidence_score": round(confidence, 4),
        "warnings": all_warnings[:10],
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Meta-Policy engine.")
    parser.add_argument("--civilization-metasupervisor-output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_metapolicy_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_metapolicy_history.jsonl")
    args = parser.parse_args()

    metasupervisor = _read_json(Path(args.civilization_metasupervisor_output_json))
    judge = _read_json(Path(args.civilization_judge_output_json))
    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    rows = build_metapolicy(metasupervisor, judge, autodrive, actuator)

    p_out = Path(args.output_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_metapolicy_json={p_out}")
    print(f"civilization_metapolicy_summary_json={p_summary}")
    print(f"civilization_metapolicy_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
