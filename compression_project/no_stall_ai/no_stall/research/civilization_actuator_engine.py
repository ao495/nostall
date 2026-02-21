"""Civilization Actuator Layer engine (30th line)."""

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


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _phase_from_ci(ci: float) -> str:
    if ci < 0.20:
        return "Recovery"
    if ci < 0.40:
        return "Stabilize"
    if ci < 0.60:
        return "Growth"
    if ci < 0.80:
        return "Peak"
    return "Convergence"


def _normalize_mix(p: float, n: float, r: float) -> Tuple[float, float, float]:
    p = max(0.0, p)
    n = max(0.0, n)
    r = max(0.0, r)
    s = p + n + r
    if s <= 1e-9:
        return 0.2, 0.2, 0.6
    return p / s, n / s, r / s


def build_actuator(
    navigation: Dict[str, Any],
    ci_data: Dict[str, Any],
    flow_profile: Dict[str, Any],
    steering_profile: Dict[str, Any],
    injection_summary: Dict[str, Any],
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()

    ci = _safe_float(ci_data.get("ci"), 0.0)
    phase = str(ci_data.get("phase", "")).strip() or _phase_from_ci(ci)
    nav_vector = (
        navigation.get("navigation_vector", {})
        if isinstance(navigation.get("navigation_vector"), dict)
        else {}
    )
    nav_impact = (
        navigation.get("expected_impact", {})
        if isinstance(navigation.get("expected_impact"), dict)
        else {}
    )
    nav_mix = (
        navigation.get("recommended_insight_mix", {})
        if isinstance(navigation.get("recommended_insight_mix"), dict)
        else {}
    )

    p = _safe_float(nav_mix.get("priority"), 0.0)
    n = _safe_float(nav_mix.get("novelty"), 0.0)
    r = _safe_float(nav_mix.get("repair"), 0.0)
    p, n, r = _normalize_mix(p, n, r)

    # Safety-aware mix adjustment.
    if r > 0.7:
        n += 0.10
    if phase in {"Decline", "Recovery"}:
        p += 0.15
    p, n, r = _normalize_mix(p, n, r)

    base_generation = max(1, int(_safe_float(flow_profile.get("generated_count"), 1.0)))
    generation_multiplier = 1.0 + (p * 0.6 + n * 0.3 + r * 0.1)
    generation_multiplier = _clip(generation_multiplier, 0.5, 1.5)
    target_generation = max(1, int(round(base_generation * generation_multiplier)))

    direction = (
        steering_profile.get("direction", {})
        if isinstance(steering_profile.get("direction"), dict)
        else {}
    )
    current_signal = _safe_float(direction.get("signal"), 0.0)
    current_constraint = _safe_float(direction.get("constraint"), 0.0)
    current_delta = _safe_float(direction.get("delta"), 0.0)

    signal_update = _clip(_safe_float(nav_vector.get("signal"), 0.0) * 0.25, -0.25, 0.25)
    constraint_update = _clip(
        _safe_float(nav_vector.get("constraint"), 0.0) * 0.20,
        -0.25,
        0.25,
    )
    delta_update = _clip(_safe_float(nav_vector.get("delta"), 0.0) * 0.15, -0.25, 0.25)

    steering_targets = {
        "signal_target": round(_clip(current_signal + signal_update, -1.0, 1.0), 4),
        "constraint_target": round(_clip(current_constraint + constraint_update, -1.0, 1.0), 4),
        "delta_target": round(_clip(current_delta + delta_update, -1.0, 1.0), 4),
    }

    # Stabilizer adjustments with phase rules and guard.
    repair_boost = 0.0
    signal_boost = 0.0
    constraint_boost = 0.0
    delta_adjust = 0.0
    novelty_boost = 0.0
    if phase == "Decline":
        repair_boost += 0.20
        delta_adjust -= 0.05
    elif phase == "Recovery":
        repair_boost += 0.10
    elif phase == "Stabilize":
        signal_boost += 0.05
    elif phase == "Growth":
        novelty_boost += 0.10

    stabilizer_vector = {
        "repair_boost": round(_clip(repair_boost, -0.25, 0.25), 4),
        "signal_boost": round(_clip(signal_boost, -0.25, 0.25), 4),
        "constraint_boost": round(_clip(constraint_boost, -0.25, 0.25), 4),
        "delta_adjust": round(_clip(delta_adjust, -0.25, 0.25), 4),
        "novelty_boost": round(_clip(novelty_boost, -0.25, 0.25), 4),
    }

    steering_update_score = max(0.0, (signal_update + constraint_update + delta_update) / 3.0)
    stabilizer_score = max(
        0.0,
        (
            stabilizer_vector["repair_boost"]
            + stabilizer_vector["signal_boost"]
            + stabilizer_vector["constraint_boost"]
            + max(0.0, stabilizer_vector["delta_adjust"])
            + stabilizer_vector["novelty_boost"]
        )
        / 5.0,
    )
    expected_ci_gain = (
        0.50 * _safe_float(nav_impact.get("ci_shift"), 0.0)
        + 0.30 * steering_update_score
        + 0.20 * stabilizer_score
    )

    actuator_mode = "normal"
    if expected_ci_gain < 0:
        actuator_mode = "repair-heavy"
        p, n, r = _normalize_mix(0.05, 0.10, 0.85)
        expected_ci_gain = 0.0

    safety_guard = {
        "steering_delta_limit_ok": (
            abs(signal_update) <= 0.25 and abs(constraint_update) <= 0.25 and abs(delta_update) <= 0.25
        ),
        "generation_limit_ok": (0.5 <= generation_multiplier <= 1.5),
        "stabilizer_limit_ok": all(abs(_safe_float(v, 0.0)) <= 0.25 for v in stabilizer_vector.values()),
        "fallback_mode": actuator_mode,
    }

    injection_info = {
        "generated_count": int(_safe_float(injection_summary.get("generated_count"), 0.0)),
        "avg_injection_weight": round(_safe_float(injection_summary.get("average_injection_weight"), 0.0), 4),
    }

    output = {
        "generated_utc": now,
        "phase": phase,
        "ci": round(ci, 4),
        "input_navigation_vector": {
            "signal": round(_safe_float(nav_vector.get("signal"), 0.0), 4),
            "constraint": round(_safe_float(nav_vector.get("constraint"), 0.0), 4),
            "delta": round(_safe_float(nav_vector.get("delta"), 0.0), 4),
        },
        "applied_insight_mix": {
            "priority": round(p, 4),
            "novelty": round(n, 4),
            "repair": round(r, 4),
        },
        "generation_control": {
            "base_generation": base_generation,
            "generation_multiplier": round(generation_multiplier, 4),
            "target_generation": target_generation,
        },
        "steering_adjustment": {
            "before": {
                "signal": round(current_signal, 4),
                "constraint": round(current_constraint, 4),
                "delta": round(current_delta, 4),
            },
            "delta": {
                "signal": round(signal_update, 4),
                "constraint": round(constraint_update, 4),
                "delta": round(delta_update, 4),
            },
            "after": steering_targets,
        },
        "stabilizer_adjustment": stabilizer_vector,
        "expected_effect": {
            "expected_ci_gain": round(_clip(expected_ci_gain, 0.0, 1.0), 4),
            "phase_next": _phase_from_ci(min(1.0, ci + max(0.0, expected_ci_gain))),
            "risk_reduction_estimate": round(_clip(_safe_float(nav_impact.get("risk_reduction"), 0.0), 0.0, 1.0), 4),
        },
        "safety_guard": safety_guard,
        "injection_observation": injection_info,
        "actions": [
            "Apply insight mix to next generation cycle.",
            "Apply steering target offsets to controller.",
            "Apply stabilizer vector to self-repair policy.",
        ],
    }

    history_row = {
        "timestamp": now,
        "phase": phase,
        "ci": round(ci, 4),
        "actuator_mode": actuator_mode,
        "target_generation": target_generation,
        "mix": output["applied_insight_mix"],
        "expected_ci_gain": output["expected_effect"]["expected_ci_gain"],
        "phase_next": output["expected_effect"]["phase_next"],
        "safety_guard": safety_guard,
    }

    summary = {
        "actuator_mode": actuator_mode,
        "phase": phase,
        "target_generation": target_generation,
        "applied_insight_mix": output["applied_insight_mix"],
        "steering_after": steering_targets,
        "stabilizer_adjustment": stabilizer_vector,
        "expected_ci_gain": output["expected_effect"]["expected_ci_gain"],
        "phase_next": output["expected_effect"]["phase_next"],
        "safety_guard": safety_guard,
        "recommended_actions": output["actions"],
    }
    return {"output": output, "history": history_row, "summary": summary}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Actuator Layer.")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--insight-injection-summary-json", default="no_stall/research/generated_insights_summary.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_actuator_history.jsonl")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_actuator_summary.json")
    args = parser.parse_args()

    navigation = _read_json(Path(args.civilization_navigation_json))
    ci_data = _read_json(Path(args.civilization_index_json))
    flow_profile = _read_json(Path(args.insight_flow_profile_json))
    steering_profile = _read_json(Path(args.insight_steering_profile_json))
    injection_summary = _read_json(Path(args.insight_injection_summary_json))

    rows = build_actuator(
        navigation=navigation,
        ci_data=ci_data,
        flow_profile=flow_profile,
        steering_profile=steering_profile,
        injection_summary=injection_summary,
    )

    out_path = Path(args.output_json)
    history_path = Path(args.history_jsonl)
    summary_path = Path(args.summary_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with history_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")
    summary_path.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_actuator_output_json={out_path}")
    print(f"civilization_actuator_history_jsonl={history_path}")
    print(f"civilization_actuator_summary_json={summary_path}")


if __name__ == "__main__":
    main()
