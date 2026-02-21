"""Civilization Multi-Agent Synthesizer engine (39th line)."""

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


def _norm_mix(m: Dict[str, float]) -> Dict[str, float]:
    p = max(0.0, _safe_float(m.get("priority"), 0.0))
    n = max(0.0, _safe_float(m.get("novelty"), 0.0))
    r = max(0.0, _safe_float(m.get("repair"), 0.0))
    s = p + n + r
    if s <= 1e-9:
        return {"priority": 0.1, "novelty": 0.1, "repair": 0.8}
    return {"priority": p / s, "novelty": n / s, "repair": r / s}


def _agent_template() -> Dict[str, Any]:
    return {
        "mix_delta": {"priority": 0.0, "novelty": 0.0, "repair": 0.0},
        "steering_delta": {"signal": 0.0, "constraint": 0.0, "delta": 0.0},
        "generation_step": 0,
        "confidence": 0.5,
    }


def _extract_mix_from_flow(flow: Dict[str, Any]) -> Dict[str, float]:
    ratio = flow.get("ratio", {}) if isinstance(flow.get("ratio"), dict) else {}
    return _norm_mix(
        {
            "priority": _safe_float(ratio.get("priority"), 0.0),
            "novelty": _safe_float(ratio.get("novelty"), 0.0),
            "repair": _safe_float(ratio.get("repair"), 1.0),
        }
    )


def _extract_mix_from_autodrive(autodrive: Dict[str, Any], fallback: Dict[str, float]) -> Dict[str, float]:
    mix = autodrive.get("mix_after", {}) if isinstance(autodrive.get("mix_after"), dict) else {}
    if not mix:
        return fallback
    return _norm_mix(
        {
            "priority": _safe_float(mix.get("priority"), fallback.get("priority", 0.0)),
            "novelty": _safe_float(mix.get("novelty"), fallback.get("novelty", 0.0)),
            "repair": _safe_float(mix.get("repair"), fallback.get("repair", 1.0)),
        }
    )


def _extract_steer_from_autodrive(autodrive: Dict[str, Any], steering: Dict[str, Any]) -> Dict[str, float]:
    st = autodrive.get("steering_after", {}) if isinstance(autodrive.get("steering_after"), dict) else {}
    if st:
        return {
            "signal": _safe_float(st.get("signal_target"), 0.0),
            "constraint": _safe_float(st.get("constraint_target"), 0.0),
            "delta": _safe_float(st.get("delta_target"), 0.0),
        }
    d = steering.get("direction", {}) if isinstance(steering.get("direction"), dict) else {}
    return {
        "signal": _safe_float(d.get("signal"), 0.0),
        "constraint": _safe_float(d.get("constraint"), 0.0),
        "delta": _safe_float(d.get("delta"), 0.0),
    }


def _variance(vals: List[float]) -> float:
    if not vals:
        return 0.0
    m = sum(vals) / len(vals)
    return sum((x - m) ** 2 for x in vals) / len(vals)


def _conflict_matrix(agents: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    names = list(agents.keys())
    mat: Dict[str, Dict[str, float]] = {}
    vec: Dict[str, List[float]] = {}
    for k, v in agents.items():
        md = v.get("mix_delta", {})
        sd = v.get("steering_delta", {})
        vec[k] = [
            _safe_float(md.get("priority"), 0.0),
            _safe_float(md.get("novelty"), 0.0),
            _safe_float(md.get("repair"), 0.0),
            _safe_float(sd.get("signal"), 0.0),
            _safe_float(sd.get("constraint"), 0.0),
            _safe_float(sd.get("delta"), 0.0),
            _safe_float(v.get("generation_step"), 0.0),
        ]
    for a in names:
        mat[a] = {}
        for b in names:
            if a == b:
                mat[a][b] = 0.0
                continue
            diff = [x - y for x, y in zip(vec[a], vec[b])]
            dist = math.sqrt(sum(d * d for d in diff))
            mat[a][b] = round(_clip(dist / 0.35, 0.0, 1.0), 4)
    return mat


def build_multiagent(
    causal_decision: Dict[str, Any],
    meta_causality: Dict[str, Any],
    kernel: Dict[str, Any],
    metapolicy: Dict[str, Any],
    navigation: Dict[str, Any],
    lattice: Dict[str, Any],
    actuator: Dict[str, Any],
    autodrive: Dict[str, Any],
    flow: Dict[str, Any],
    steering: Dict[str, Any],
    history: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    mix_flow = _extract_mix_from_flow(flow)
    mix_base = _extract_mix_from_autodrive(autodrive, mix_flow)
    steer_base = _extract_steer_from_autodrive(autodrive, steering)
    generation_base = int(_safe_float(autodrive.get("generation_after"), _safe_float(actuator.get("generation_after"), 1)))

    # Inputs for agents
    lmetrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    tension = _safe_float(lmetrics.get("tension"), _safe_float(kernel.get("metrics", {}).get("tension"), 0.0))
    entropy = _safe_float(lmetrics.get("entropy"), _safe_float(kernel.get("metrics", {}).get("entropy"), 0.0))
    cohesion = _safe_float(lmetrics.get("cohesion"), _safe_float(kernel.get("metrics", {}).get("cohesion"), 0.0))

    fsum = meta_causality.get("summary", {}) if isinstance(meta_causality.get("summary"), dict) else {}
    dominant_factor = str(meta_causality.get("dominant_factor", fsum.get("dominant_factor", "repair_mix")))
    top_edges = meta_causality.get("top_edges", []) if isinstance(meta_causality.get("top_edges"), list) else []
    top_causal = top_edges[0] if top_edges and isinstance(top_edges[0], dict) else {}
    top_causal_strength = _safe_float(top_causal.get("causality"), 0.3)

    nav_vec = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    decline_risk = _safe_float(navigation.get("input_state", {}).get("decline_risk"), _safe_float(kernel.get("metrics", {}).get("decline_risk"), 0.0))
    growth_prob = _safe_float(navigation.get("input_state", {}).get("growth_probability"), 0.0)

    policy_targets = metapolicy.get("policy_targets", {}) if isinstance(metapolicy.get("policy_targets"), dict) else {}
    target_mix = policy_targets.get("insight_mix_target", {}) if isinstance(policy_targets.get("insight_mix_target"), dict) else {}
    target_gen = int(_safe_float(policy_targets.get("generation_plan", {}).get("target_generation"), generation_base))

    agents: Dict[str, Dict[str, Any]] = {}

    # 1) Insight Agent
    a = _agent_template()
    if mix_base["repair"] > 0.85:
        a["mix_delta"]["novelty"] = 0.02
        a["mix_delta"]["repair"] = -0.02
    else:
        a["mix_delta"]["priority"] = 0.01
        a["mix_delta"]["repair"] = -0.01
    a["confidence"] = 0.55
    agents["insight_agent"] = a

    # 2) Drift Agent
    a = _agent_template()
    if tension > 0.9:
        a["steering_delta"]["delta"] = -0.01
        a["mix_delta"]["repair"] = 0.03
        a["generation_step"] = 0
    if cohesion < 0.08:
        a["mix_delta"]["repair"] += 0.02
    a["confidence"] = 0.7
    agents["drift_agent"] = a

    # 3) Navigation Agent
    a = _agent_template()
    a["steering_delta"]["signal"] = 0.2 * _safe_float(nav_vec.get("signal"), 0.0)
    a["steering_delta"]["constraint"] = 0.2 * _safe_float(nav_vec.get("constraint"), 0.0)
    a["steering_delta"]["delta"] = 0.2 * _safe_float(nav_vec.get("delta"), 0.0)
    a["confidence"] = 0.65
    agents["navigation_agent"] = a

    # 4) Risk Agent
    a = _agent_template()
    if decline_risk > 0.15:
        a["mix_delta"]["repair"] = 0.05
        a["mix_delta"]["novelty"] = -0.03
        a["generation_step"] = 0
    if decline_risk > 0.25:
        a["mix_delta"]["repair"] = 0.08
        a["mix_delta"]["novelty"] = -0.05
    a["confidence"] = _clip(0.6 + decline_risk, 0.6, 0.95)
    agents["risk_agent"] = a

    # 5) Policy Agent
    a = _agent_template()
    t_mix = _norm_mix(
        {
            "priority": _safe_float(target_mix.get("priority"), mix_base["priority"]),
            "novelty": _safe_float(target_mix.get("novelty"), mix_base["novelty"]),
            "repair": _safe_float(target_mix.get("repair"), mix_base["repair"]),
        }
    )
    a["mix_delta"]["priority"] = _clip(t_mix["priority"] - mix_base["priority"], -0.05, 0.05)
    a["mix_delta"]["novelty"] = _clip(t_mix["novelty"] - mix_base["novelty"], -0.05, 0.05)
    a["mix_delta"]["repair"] = _clip(t_mix["repair"] - mix_base["repair"], -0.05, 0.05)
    a["generation_step"] = int(_clip(target_gen - generation_base, 0, 1))
    a["confidence"] = 0.62
    agents["policy_agent"] = a

    # 6) Structure Agent
    a = _agent_template()
    if entropy < 0.1:
        a["mix_delta"]["novelty"] = 0.02
        a["mix_delta"]["repair"] = -0.02
    if tension > 1.0:
        a["steering_delta"]["delta"] = -0.01
        a["steering_delta"]["constraint"] = 0.01
    a["confidence"] = 0.68
    agents["structure_agent"] = a

    # 7) Causality Agent
    a = _agent_template()
    decision_vec = causal_decision.get("decision_vector", {}) if isinstance(causal_decision.get("decision_vector"), dict) else {}
    c_mix = decision_vec.get("mix_delta", {}) if isinstance(decision_vec.get("mix_delta"), dict) else {}
    c_st = decision_vec.get("steering_delta", {}) if isinstance(decision_vec.get("steering_delta"), dict) else {}
    a["mix_delta"]["priority"] = _safe_float(c_mix.get("priority"), 0.0)
    a["mix_delta"]["novelty"] = _safe_float(c_mix.get("novelty"), 0.0)
    a["mix_delta"]["repair"] = _safe_float(c_mix.get("repair"), 0.0)
    a["steering_delta"]["signal"] = _safe_float(c_st.get("signal"), 0.0)
    a["steering_delta"]["constraint"] = _safe_float(c_st.get("constraint"), 0.0)
    a["steering_delta"]["delta"] = _safe_float(c_st.get("delta"), 0.0)
    a["generation_step"] = int(_safe_float(decision_vec.get("generation_step"), 0))
    a["confidence"] = _clip(0.65 + 0.3 * top_causal_strength, 0.65, 0.98)
    agents["causality_agent"] = a

    weights = {
        "causality_agent": 0.22,
        "risk_agent": 0.18,
        "drift_agent": 0.16,
        "structure_agent": 0.14,
        "navigation_agent": 0.12,
        "policy_agent": 0.10,
        "insight_agent": 0.08,
    }

    # Weighted merge
    synth_mix_delta = {"priority": 0.0, "novelty": 0.0, "repair": 0.0}
    synth_st_delta = {"signal": 0.0, "constraint": 0.0, "delta": 0.0}
    synth_step = 0.0
    for k, a in agents.items():
        w = _safe_float(weights.get(k), 0.0)
        md = a.get("mix_delta", {})
        sd = a.get("steering_delta", {})
        synth_mix_delta["priority"] += w * _safe_float(md.get("priority"), 0.0)
        synth_mix_delta["novelty"] += w * _safe_float(md.get("novelty"), 0.0)
        synth_mix_delta["repair"] += w * _safe_float(md.get("repair"), 0.0)
        synth_st_delta["signal"] += w * _safe_float(sd.get("signal"), 0.0)
        synth_st_delta["constraint"] += w * _safe_float(sd.get("constraint"), 0.0)
        synth_st_delta["delta"] += w * _safe_float(sd.get("delta"), 0.0)
        synth_step += w * _safe_float(a.get("generation_step"), 0.0)

    # Conflict level
    flat_vectors = []
    for a in agents.values():
        md = a.get("mix_delta", {})
        sd = a.get("steering_delta", {})
        flat_vectors.extend(
            [
                _safe_float(md.get("priority"), 0.0),
                _safe_float(md.get("novelty"), 0.0),
                _safe_float(md.get("repair"), 0.0),
                _safe_float(sd.get("signal"), 0.0),
                _safe_float(sd.get("constraint"), 0.0),
                _safe_float(sd.get("delta"), 0.0),
                _safe_float(a.get("generation_step"), 0.0),
            ]
        )
    conflict_level = _clip(math.sqrt(_variance(flat_vectors)) / 0.2, 0.0, 1.0)

    # Kernel constraints
    modifiers = kernel.get("global_modifiers", {}) if isinstance(kernel.get("global_modifiers"), dict) else {}
    steering_cap = _safe_float(modifiers.get("steering_cap"), 0.07)
    novelty_min = _safe_float(modifiers.get("novelty_min"), 0.02)
    repair_min = _safe_float(modifiers.get("repair_min"), 0.5)
    generation_max_step = int(_safe_float(modifiers.get("generation_max_step"), 1))

    mix_after = _norm_mix(
        {
            "priority": mix_base["priority"] + synth_mix_delta["priority"],
            "novelty": mix_base["novelty"] + synth_mix_delta["novelty"],
            "repair": mix_base["repair"] + synth_mix_delta["repair"],
        }
    )
    kernel_passed = True
    reasoning: List[str] = [
        f"dominant_factor={dominant_factor}",
        f"top_causal_strength={top_causal_strength:.4f}",
        f"conflict_level={conflict_level:.4f}",
    ]

    if mix_after["novelty"] < novelty_min:
        mix_after["novelty"] = novelty_min
        kernel_passed = False
        reasoning.append("novelty_min clamp applied")
    if mix_after["repair"] < repair_min:
        mix_after["repair"] = repair_min
        kernel_passed = False
        reasoning.append("repair_min clamp applied")
    mix_after = _norm_mix(mix_after)

    synth_mix_delta = {
        "priority": round(mix_after["priority"] - mix_base["priority"], 4),
        "novelty": round(mix_after["novelty"] - mix_base["novelty"], 4),
        "repair": round(mix_after["repair"] - mix_base["repair"], 4),
    }

    steer_after = {
        "signal": steer_base["signal"] + synth_st_delta["signal"],
        "constraint": steer_base["constraint"] + synth_st_delta["constraint"],
        "delta": steer_base["delta"] + synth_st_delta["delta"],
    }
    ssum = abs(steer_after["signal"]) + abs(steer_after["constraint"]) + abs(steer_after["delta"])
    if ssum > steering_cap:
        scale = steering_cap / max(ssum, 1e-9)
        steer_after = {k: v * scale for k, v in steer_after.items()}
        kernel_passed = False
        reasoning.append("steering_cap clamp applied")
    synth_st_delta = {
        "signal": round(steer_after["signal"] - steer_base["signal"], 4),
        "constraint": round(steer_after["constraint"] - steer_base["constraint"], 4),
        "delta": round(steer_after["delta"] - steer_base["delta"], 4),
    }

    generation_step = int(round(synth_step))
    if generation_step > generation_max_step:
        generation_step = generation_max_step
        kernel_passed = False
        reasoning.append("generation_max_step clamp applied")
    if generation_step < 0:
        generation_step = 0
    if decline_risk > 0.20:
        generation_step = 0
        reasoning.append("risk guard: generation frozen")

    risk_modulation = round(_clip(-0.7 * decline_risk + 0.3 * growth_prob, -1.0, 1.0), 4)

    # Consensus and synthesis score
    conf_values = [_safe_float(a.get("confidence"), 0.0) for a in agents.values()]
    consensus_factor = _clip(1.0 - conflict_level, 0.0, 1.0)
    avg_conf = sum(conf_values) / max(1, len(conf_values))
    synthesis_score = _clip(0.5 * avg_conf + 0.3 * consensus_factor + 0.2 * (1.0 if kernel_passed else 0.6), 0.0, 1.0)

    # Dominant agent by weighted confidence*delta magnitude
    dom_scores: Dict[str, float] = {}
    for k, a in agents.items():
        md = a.get("mix_delta", {})
        sd = a.get("steering_delta", {})
        mag = (
            abs(_safe_float(md.get("priority"), 0.0))
            + abs(_safe_float(md.get("novelty"), 0.0))
            + abs(_safe_float(md.get("repair"), 0.0))
            + abs(_safe_float(sd.get("signal"), 0.0))
            + abs(_safe_float(sd.get("constraint"), 0.0))
            + abs(_safe_float(sd.get("delta"), 0.0))
            + abs(_safe_float(a.get("generation_step"), 0.0)) * 0.03
        )
        dom_scores[k] = _safe_float(weights.get(k), 0.0) * _safe_float(a.get("confidence"), 0.0) * mag
    dominant_agent = max(dom_scores, key=dom_scores.get) if dom_scores else "causality_agent"

    conflict_mat = _conflict_matrix(agents)
    suggested_resolution = (
        "risk_agent と causality_agent の重みを優先し、novelty を抑制"
        if conflict_level > 0.6
        else "weighted merge を維持し、policy_agent で微調整"
    )

    output = {
        "timestamp": ts,
        "agents": agents,
        "weights": weights,
        "synthesized_action": {
            "mix_before": {k: round(v, 4) for k, v in mix_base.items()},
            "mix_delta": synth_mix_delta,
            "mix_after": {k: round(v, 4) for k, v in mix_after.items()},
            "steering_before": {k: round(v, 4) for k, v in steer_base.items()},
            "steering_delta": synth_st_delta,
            "steering_after": {k: round(v, 4) for k, v in steer_after.items()},
            "generation_before": generation_base,
            "generation_step": generation_step,
            "generation_after": generation_base + generation_step,
            "risk_modulation": risk_modulation,
        },
        "synthesis_score": round(synthesis_score, 4),
        "conflict_level": round(conflict_level, 4),
        "kernel_passed": kernel_passed,
        "reasoning": reasoning,
    }

    consensus = {
        "timestamp": ts,
        "consensus_factor": round(consensus_factor, 4),
        "conflict_matrix": conflict_mat,
        "dominant_agent": dominant_agent,
        "suggested_resolution": suggested_resolution,
    }

    hist = {
        "timestamp": ts,
        "synthesis_score": round(synthesis_score, 4),
        "conflict_level": round(conflict_level, 4),
        "kernel_passed": kernel_passed,
        "dominant_agent": dominant_agent,
        "generation_step": generation_step,
        "mix_delta": synth_mix_delta,
        "steering_delta": synth_st_delta,
    }
    return {"output": output, "consensus": consensus, "history": hist}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Multi-Agent Synthesizer engine.")
    parser.add_argument("--civilization-causal-decision-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--civilization-meta-causality-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--civilization-alignment-kernel-json", default="no_stall/research/civilization_alignment_kernel.json")
    parser.add_argument("--civilization-metapolicy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_multiagent_output.json")
    parser.add_argument("--output-consensus-json", default="no_stall/research/civilization_multiagent_consensus.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_multiagent_history.jsonl")
    args = parser.parse_args()

    causal_decision = _read_json(Path(args.civilization_causal_decision_json))
    meta_causality = _read_json(Path(args.civilization_meta_causality_json))
    kernel = _read_json(Path(args.civilization_alignment_kernel_json))
    metapolicy = _read_json(Path(args.civilization_metapolicy_json))
    navigation = _read_json(Path(args.civilization_navigation_json))
    lattice = _read_json(Path(args.civilization_lattice_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    steering = _read_json(Path(args.insight_steering_profile_json))
    flow = _read_json(Path(args.insight_flow_profile_json))
    history = _read_jsonl(Path(args.history_jsonl))

    rows = build_multiagent(
        causal_decision=causal_decision,
        meta_causality=meta_causality,
        kernel=kernel,
        metapolicy=metapolicy,
        navigation=navigation,
        lattice=lattice,
        actuator=actuator,
        autodrive=autodrive,
        flow=flow,
        steering=steering,
        history=history,
    )

    p_out = Path(args.output_json)
    p_consensus = Path(args.output_consensus_json)
    p_history = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_consensus.write_text(json.dumps(rows["consensus"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_history.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_multiagent_output_json={p_out}")
    print(f"civilization_multiagent_consensus_json={p_consensus}")
    print(f"civilization_multiagent_history_jsonl={p_history}")


if __name__ == "__main__":
    main()
