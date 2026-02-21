"""Civilization Structural-Intelligence engine (43rd line)."""

from __future__ import annotations

import argparse
import json
import math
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


def _calc_mesh_density(lattice: Dict[str, Any]) -> Tuple[float, int, int]:
    nodes = lattice.get("nodes", []) if isinstance(lattice.get("nodes"), list) else []
    edges = lattice.get("edges", []) if isinstance(lattice.get("edges"), list) else []
    n = len(nodes)
    e = len(edges)
    denom = n * (n - 1) / 2 if n > 1 else 1.0
    density = _clip(e / denom, 0.0, 1.0)
    return density, n, e


def _calc_causal_entropy(meta_causality: Dict[str, Any]) -> float:
    if "entropy" in meta_causality:
        return _clip(_safe_float(meta_causality.get("entropy"), 0.0), 0.0, 1.0)
    edges = meta_causality.get("edges", []) if isinstance(meta_causality.get("edges"), list) else []
    weights = [_safe_float(e.get("causality"), 0.0) for e in edges if isinstance(e, dict)]
    weights = [w for w in weights if w > 0]
    if not weights:
        return 1.0
    total = sum(weights)
    probs = [w / total for w in weights]
    h = -sum(p * math.log(p + 1e-12) for p in probs)
    h_norm = h / max(math.log(len(probs) + 1e-12), 1e-9)
    return _clip(h_norm, 0.0, 1.0)


def _pattern(mesh_density: float, structural_score: float) -> str:
    if mesh_density < 0.15:
        return "Fragmented"
    if mesh_density < 0.35:
        return "Linear-Stack"
    if mesh_density < 0.55:
        return "Tri-Axis Mesh"
    if structural_score < 0.75:
        return "Unified Core"
    return "Hyper-Mesh"


def _add_action(actions: Dict[str, float], name: str, weight: float) -> None:
    actions[name] = round(actions.get(name, 0.0) + weight, 4)


def build_structural_intelligence(
    lattice: Dict[str, Any],
    kernel: Dict[str, Any],
    meta_causality: Dict[str, Any],
    metasupervisor: Dict[str, Any],
    starmap: Dict[str, Any],
    flow: Dict[str, Any],
    ci: Dict[str, Any],
    adaptive_loop: Dict[str, Any],
    causal_decision: Dict[str, Any],
    policy_orchestrator: Dict[str, Any],
    autoexecutor: Dict[str, Any],
    judge: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    mesh_density, node_count, edge_count = _calc_mesh_density(lattice)
    causal_entropy = _calc_causal_entropy(meta_causality)
    causal_integrity = _clip(1.0 - causal_entropy, 0.0, 1.0)

    inv = kernel.get("invariants", {}) if isinstance(kernel.get("invariants"), dict) else {}
    fail_count = sum(1 for v in inv.values() if str(v) == "FAIL")
    warn_count = sum(1 for v in inv.values() if str(v) == "WARN")
    alignment_consistency = _clip(1.0 - (fail_count * 0.15 + warn_count * 0.05), 0.0, 1.0)

    signal = _safe_float(flow.get("signal", {}).get("decline_ratio"), _safe_float(flow.get("ratio", {}).get("priority"), 0.0))
    constraint = _safe_float(flow.get("signal", {}).get("density_balance"), _safe_float(flow.get("ratio", {}).get("repair"), 0.0))
    delta = _safe_float(flow.get("signal", {}).get("growing_ratio"), _safe_float(flow.get("ratio", {}).get("novelty"), 0.0))
    dynamical_balance = _clip(1.0 - abs(signal - constraint) * 0.7 - abs(delta) * 0.3, 0.0, 1.0)

    decision_strength = _safe_float(causal_decision.get("decision_strength"), 0.0)
    decision_stability = _clip(1.0 - abs(decision_strength - 0.5) * 2.0, 0.0, 1.0)

    structural_score = _clip(
        0.25 * mesh_density
        + 0.25 * causal_integrity
        + 0.20 * alignment_consistency
        + 0.20 * dynamical_balance
        + 0.10 * decision_stability,
        0.0,
        1.0,
    )
    structure_pattern = _pattern(mesh_density, structural_score)

    # weak points
    weak_points: List[str] = []
    if mesh_density < 0.30:
        weak_points.append("low_mesh_density")
    if causal_entropy > 0.25:
        weak_points.append("causal_entropy_high")
    if fail_count >= 2:
        weak_points.append("alignment_instability")
    if bool(adaptive_loop.get("requires_executor_throttle", False)):
        weak_points.append("loop_overload")
    if abs(signal - constraint) > 0.4:
        weak_points.append("axis_imbalance")
    if decision_strength < 0.2 or decision_strength > 0.8:
        weak_points.append("decision_overbias")

    # action plan
    actions: Dict[str, float] = {}
    if "low_mesh_density" in weak_points:
        _add_action(actions, "increase_mesh_density", 0.4)
    if "loop_overload" in weak_points:
        _add_action(actions, "reduce_fragmentation", 0.3)
    if "causal_entropy_high" in weak_points:
        _add_action(actions, "patch_causal_gaps", 0.5)
    if "axis_imbalance" in weak_points:
        _add_action(actions, "rebalance_signal_constraint", 0.3)
    if "decision_overbias" in weak_points:
        _add_action(actions, "stabilize_decision_core", 0.5)
    if not actions:
        _add_action(actions, "maintain_unified_core", 0.2)

    sorted_actions = sorted(actions.items(), key=lambda kv: kv[1], reverse=True)
    top_3_actions = [{"action": k, "weight": round(v, 4)} for k, v in sorted_actions[:3]]

    expected_ci_gain = _clip(
        0.4 * structural_score
        + 0.2 * _safe_float(adaptive_loop.get("homeostasis_score"), 0.0)
        + 0.2 * _safe_float(autoexecutor.get("expected_ci_gain"), 0.0)
        + 0.2 * _safe_float(adaptive_loop.get("cycle_trend", {}).get("rate"), 0.0),
        -1.0,
        1.0,
    )

    generation_shift_suggestion = 0.0
    if structure_pattern in {"Fragmented", "Linear-Stack"}:
        generation_shift_suggestion = -1.0
    elif structure_pattern in {"Unified Core", "Hyper-Mesh"} and structural_score > 0.7:
        generation_shift_suggestion = 1.0

    core = {
        "timestamp": ts,
        "structural_score": round(structural_score, 4),
        "structure_pattern": structure_pattern,
        "mesh_density": round(mesh_density, 4),
        "causal_entropy": round(causal_entropy, 4),
        "causal_integrity": round(causal_integrity, 4),
        "alignment_consistency": round(alignment_consistency, 4),
        "dynamical_balance": round(dynamical_balance, 4),
        "decision_stability": round(decision_stability, 4),
        "weak_points": weak_points,
        "expected_ci_gain": round(expected_ci_gain, 4),
        "generation_shift_suggestion": round(generation_shift_suggestion, 4),
    }
    actions_json = {
        "timestamp": ts,
        "action_plan": [{"action": k, "weight": round(v, 4)} for k, v in sorted_actions],
        "top_3_actions": top_3_actions,
        "context": {
            "meta_phase": str(metasupervisor.get("meta_phase", "")),
            "judge_level": str(judge.get("judge_level", {}).get("name", "")),
            "loop_phase": str(adaptive_loop.get("loop_phase", "")),
            "risk_level": str(autoexecutor.get("risk_level", "")),
        },
    }
    summary = {
        "structural_score": core["structural_score"],
        "structure_pattern": structure_pattern,
        "weak_points_count": len(weak_points),
        "top_action": top_3_actions[0]["action"] if top_3_actions else "",
        "expected_ci_gain": core["expected_ci_gain"],
        "node_count": node_count,
        "edge_count": edge_count,
    }
    history_row = {
        "timestamp": ts,
        "structural_score": core["structural_score"],
        "structure_pattern": structure_pattern,
        "weak_points_count": len(weak_points),
        "top_action": summary["top_action"],
        "expected_ci_gain": core["expected_ci_gain"],
    }
    return {"core": core, "actions": actions_json, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Structural-Intelligence engine.")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-alignment-kernel-json", default="no_stall/research/civilization_alignment_kernel.json")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-metasupervisor-output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--civilization-adaptive-loop-output-json", default="no_stall/research/civilization_adaptive_loop_output.json")
    parser.add_argument("--civilization-causal-decision-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--civilization-policy-orchestrator-json", default="no_stall/research/civilization_policy_orchestrator.json")
    parser.add_argument("--civilization-autoexecutor-output-json", default="no_stall/research/civilization_autoexecutor_output.json")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_structural_intelligence.json")
    parser.add_argument("--output-actions-json", default="no_stall/research/civilization_structural_intelligence_actions.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_structural_intelligence_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_structural_intelligence_history.jsonl")
    args = parser.parse_args()

    rows = build_structural_intelligence(
        lattice=_read_json(Path(args.civilization_lattice_json)),
        kernel=_read_json(Path(args.civilization_alignment_kernel_json)),
        meta_causality=_read_json(Path(args.civilization_meta_causality_json)),
        metasupervisor=_read_json(Path(args.civilization_metasupervisor_output_json)),
        starmap=_read_json(Path(args.concept_starmap_json)),
        flow=_read_json(Path(args.insight_flow_profile_json)),
        ci=_read_json(Path(args.civilization_index_json)),
        adaptive_loop=_read_json(Path(args.civilization_adaptive_loop_output_json)),
        causal_decision=_read_json(Path(args.civilization_causal_decision_json)),
        policy_orchestrator=_read_json(Path(args.civilization_policy_orchestrator_json)),
        autoexecutor=_read_json(Path(args.civilization_autoexecutor_output_json)),
        judge=_read_json(Path(args.civilization_judge_output_json)),
    )

    p_out = Path(args.output_json)
    p_actions = Path(args.output_actions_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["core"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_actions.write_text(json.dumps(rows["actions"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_structural_intelligence_json={p_out}")
    print(f"civilization_structural_intelligence_actions_json={p_actions}")
    print(f"civilization_structural_intelligence_summary_json={p_summary}")
    print(f"civilization_structural_intelligence_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
