"""Civilization Auto-Drive engine (31st line)."""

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


def _mode(
    ci: float,
    phase: str,
    growth_prob: float,
    decline_risk: float,
    entropy: float,
    ci_spike: bool,
) -> str:
    if ci_spike or decline_risk > 0.3:
        return "Override"
    if ci < 0.25 or phase in {"Decline", "Recovery"}:
        return "Recovery"
    if entropy < 0.08:
        return "Precision"
    if growth_prob > 0.3:
        return "Boost"
    return "Cruise"


def build_autodrive(
    ci_data: Dict[str, Any],
    lattice: Dict[str, Any],
    forecast: Dict[str, Any],
    navigation: Dict[str, Any],
    flow_profile: Dict[str, Any],
    steering_profile: Dict[str, Any],
    injection_summary: Dict[str, Any],
    history_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    ci = _safe_float(ci_data.get("ci"), 0.0)
    phase = str(ci_data.get("phase", "")).strip() or _phase_from_ci(ci)

    lattice_metrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    tension = _safe_float(lattice_metrics.get("tension"), 0.0)
    cohesion = _safe_float(lattice_metrics.get("cohesion"), 0.0)
    entropy = _safe_float(lattice_metrics.get("entropy"), 0.0)

    forecast_summary = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}
    growth_prob = _safe_float(forecast_summary.get("growth_probability"), 0.0)
    decline_risk = _safe_float(forecast_summary.get("decline_risk"), 0.0)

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

    # CI spike detection by history.
    ci_spike = False
    if len(history_rows) >= 1:
        prev_ci = _safe_float(history_rows[-1].get("ci"), ci)
        if abs(ci - prev_ci) > 0.05:
            ci_spike = True

    mode = _mode(ci, phase, growth_prob, decline_risk, entropy, ci_spike)

    # Mix rebalance (delta capped +/-0.15 from nav mix).
    p = _safe_float(nav_mix.get("priority"), 0.0)
    n = _safe_float(nav_mix.get("novelty"), 0.0)
    r = _safe_float(nav_mix.get("repair"), 0.0)
    p, n, r = _normalize_mix(p, n, r)
    base_mix = {"priority": p, "novelty": n, "repair": r}

    bias = {"p": 0.0, "n": 0.0, "r": 0.0}
    if mode == "Boost":
        bias["p"] += 0.08
        bias["n"] += 0.08
        bias["r"] -= 0.08
    elif mode == "Recovery":
        bias["r"] += 0.12
        bias["n"] -= 0.06
    elif mode == "Precision":
        bias["n"] -= 0.05
        bias["p"] += 0.02
        bias["r"] += 0.03
    elif mode == "Override":
        bias["r"] += 0.15
        bias["n"] -= 0.12
        bias["p"] -= 0.03

    # CI safety: novelty ban under 0.18.
    if ci < 0.18:
        n = 0.0

    p2 = _clip(p + bias["p"], p - 0.15, p + 0.15)
    n2 = _clip(n + bias["n"], n - 0.15, n + 0.15)
    r2 = _clip(r + bias["r"], r - 0.15, r + 0.15)
    p2, n2, r2 = _normalize_mix(p2, n2, r2)

    # Continuous variation guard (<= +/-0.12 vs last cycle if present).
    if history_rows:
        last_mix = history_rows[-1].get("mix_after", {})
        if isinstance(last_mix, dict):
            p2 = _clip(p2, _safe_float(last_mix.get("priority"), p2) - 0.12, _safe_float(last_mix.get("priority"), p2) + 0.12)
            n2 = _clip(n2, _safe_float(last_mix.get("novelty"), n2) - 0.12, _safe_float(last_mix.get("novelty"), n2) + 0.12)
            r2 = _clip(r2, _safe_float(last_mix.get("repair"), r2) - 0.12, _safe_float(last_mix.get("repair"), r2) + 0.12)
            p2, n2, r2 = _normalize_mix(p2, n2, r2)

    # Steering auto-correction.
    steering_dir = (
        steering_profile.get("direction", {})
        if isinstance(steering_profile.get("direction"), dict)
        else {}
    )
    cur_s = _safe_float(steering_dir.get("signal"), 0.0)
    cur_c = _safe_float(steering_dir.get("constraint"), 0.0)
    cur_d = _safe_float(steering_dir.get("delta"), 0.0)
    nav_s = _safe_float(nav_vector.get("signal"), 0.0)
    nav_c = _safe_float(nav_vector.get("constraint"), 0.0)
    nav_d = _safe_float(nav_vector.get("delta"), 0.0)

    ds = _clip(0.5 * nav_s - 0.2 * tension, -0.20, 0.20)
    dc = _clip(0.3 * nav_c + (0.05 if ci < 0.25 else 0.0), -0.20, 0.20)
    dd = _clip(0.4 * nav_d, -0.20, 0.20)

    # Global steering correction shrink if sum > 0.30
    steer_sum = abs(ds) + abs(dc) + abs(dd)
    if steer_sum > 0.30:
        k = 0.30 / steer_sum
        ds, dc, dd = ds * k, dc * k, dd * k

    steer_after = {
        "signal_target": round(_clip(cur_s + ds, -1.0, 1.0), 4),
        "constraint_target": round(_clip(cur_c + dc, -1.0, 1.0), 4),
        "delta_target": round(_clip(cur_d + dd, -1.0, 1.0), 4),
    }

    # Generation control with cooldown.
    flow_rate = _safe_float(flow_profile.get("flow_rate"), 0.0)
    base_generation = max(1, int(_safe_float(flow_profile.get("generated_count"), 1.0)))
    gen_mult = 1.0
    if flow_rate > 0.55:
        gen_mult *= 0.9
    elif flow_rate < 0.35:
        gen_mult *= 1.15

    # Cooldown 2 cycles for consecutive increases.
    if len(history_rows) >= 2:
        g0 = int(_safe_float(history_rows[-1].get("generation_after"), base_generation))
        g1 = int(_safe_float(history_rows[-2].get("generation_after"), base_generation))
        if g0 > g1 and gen_mult > 1.0:
            gen_mult = 1.0
    gen_mult = _clip(gen_mult, 0.6, 1.4)
    generation_after = max(1, int(round(base_generation * gen_mult)))

    # Stabilizer micro-adjustment.
    repair_boost = _clip(decline_risk * 0.15, -0.25, 0.25)
    signal_boost = _clip(growth_prob * 0.10, -0.25, 0.25)
    constraint_boost = _clip(tension * (-0.10), -0.25, 0.25)
    delta_adjust = 0.0

    stabilizer_adjust = {
        "repair_boost": round(repair_boost, 4),
        "signal_boost": round(signal_boost, 4),
        "constraint_boost": round(constraint_boost, 4),
        "delta_adjust": round(delta_adjust, 4),
    }

    delta_mix = abs(p2 - p) + abs(n2 - n) + abs(r2 - r)
    steering_change_abs = abs(ds) + abs(dc) + abs(dd)
    expected_ci_gain = (
        0.4 * _safe_float(nav_impact.get("ci_shift"), 0.0)
        + 0.3 * delta_mix
        + 0.3 * steering_change_abs
    )
    expected_ci_gain = _clip(expected_ci_gain, 0.0, 1.0)

    safety_guard = {
        "novelty_locked": bool(ci < 0.18),
        "steering_sum_limited": bool(abs(ds) + abs(dc) + abs(dd) <= 0.30),
        "mix_delta_limited": bool(
            abs(p2 - p) <= 0.12 + 1e-9 and abs(n2 - n) <= 0.12 + 1e-9 and abs(r2 - r) <= 0.12 + 1e-9
        ),
        "generation_limited": bool(0.6 <= gen_mult <= 1.4),
        "spike_override": bool(ci_spike and mode == "Override"),
    }

    if ci_spike and mode != "Override":
        mode = "Override"

    output = {
        "generated_utc": now,
        "mode": mode,
        "phase": phase,
        "ci": round(ci, 4),
        "inputs": {
            "flow_rate": round(flow_rate, 4),
            "tension": round(tension, 4),
            "cohesion": round(cohesion, 4),
            "entropy": round(entropy, 4),
            "growth_probability": round(growth_prob, 4),
            "decline_risk": round(decline_risk, 4),
        },
        "mix_before": {
            "priority": round(base_mix["priority"], 4),
            "novelty": round(base_mix["novelty"], 4),
            "repair": round(base_mix["repair"], 4),
        },
        "mix_after": {
            "priority": round(p2, 4),
            "novelty": round(n2, 4),
            "repair": round(r2, 4),
        },
        "steering_before": {"signal": round(cur_s, 4), "constraint": round(cur_c, 4), "delta": round(cur_d, 4)},
        "steering_after": steer_after,
        "generation_before": base_generation,
        "generation_after": generation_after,
        "stabilizer_adjustment": stabilizer_adjust,
        "expected_ci_gain": round(expected_ci_gain, 4),
        "expected_phase_next": _phase_from_ci(min(1.0, ci + expected_ci_gain)),
        "safety_guard": safety_guard,
        "injection_snapshot": {
            "generated_count": int(_safe_float(injection_summary.get("generated_count"), 0.0)),
            "avg_weight": round(_safe_float(injection_summary.get("average_injection_weight"), 0.0), 4),
        },
    }

    summary = {
        "mode": mode,
        "phase": phase,
        "mix_after": output["mix_after"],
        "steering_after": steer_after,
        "generation_after": generation_after,
        "stabilizer_adjustment": stabilizer_adjust,
        "expected_ci_gain": output["expected_ci_gain"],
        "expected_phase_next": output["expected_phase_next"],
        "safety_guard": safety_guard,
    }

    history = {
        "timestamp": now,
        "mode": mode,
        "phase": phase,
        "ci": round(ci, 4),
        "mix_after": output["mix_after"],
        "generation_after": generation_after,
        "expected_ci_gain": output["expected_ci_gain"],
        "expected_phase_next": output["expected_phase_next"],
        "safety_guard": safety_guard,
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Auto-Drive engine.")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--insight-injection-summary-json", default="no_stall/research/generated_insights_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_autodrive_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_autodrive_summary.json")
    args = parser.parse_args()

    ci_data = _read_json(Path(args.civilization_index_json))
    lattice = _read_json(Path(args.civilization_lattice_json))
    forecast = _read_json(Path(args.civilization_forecast_json))
    navigation = _read_json(Path(args.civilization_navigation_json))
    flow_profile = _read_json(Path(args.insight_flow_profile_json))
    steering = _read_json(Path(args.insight_steering_profile_json))
    injection_summary = _read_json(Path(args.insight_injection_summary_json))
    history_rows = _read_jsonl(Path(args.history_jsonl))

    rows = build_autodrive(
        ci_data=ci_data,
        lattice=lattice,
        forecast=forecast,
        navigation=navigation,
        flow_profile=flow_profile,
        steering_profile=steering,
        injection_summary=injection_summary,
        history_rows=history_rows,
    )

    out_json = Path(args.output_json)
    out_summary = Path(args.output_summary_json)
    history = Path(args.history_jsonl)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    history.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with history.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_autodrive_output_json={out_json}")
    print(f"civilization_autodrive_summary_json={out_summary}")
    print(f"civilization_autodrive_history_jsonl={history}")


if __name__ == "__main__":
    main()
