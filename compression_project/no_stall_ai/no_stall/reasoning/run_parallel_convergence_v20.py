from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .reasoning_filter_loop import ReasoningFilterLoop
from .run_parallel_convergence_v10 import (
    _append_trace_history,
    _compute_policy_adjustment,
    _compute_stability_from_rows,
    _read_json,
    _to_float,
)


DEFAULT_PLAN_JSON = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_TRACE_JSON = Path("no_stall/reasoning/output/convergence_trace_v01.json")
DEFAULT_TRACE_HISTORY_JSONL = Path("no_stall/reasoning/output/convergence_trace_history_v01.jsonl")
DEFAULT_COMPARE_JSON = Path("no_stall/reasoning/output/convergence_parallel_compare_v20.json")
DEFAULT_SELF_HEAL_POLICY_JSON = Path("no_stall/reasoning/output/convergence_self_heal_policy_v063.json")
DEFAULT_DRIFT_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_CIV_STATE_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_state_v20.json")
DEFAULT_CIV_INSIGHT_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json")
DEFAULT_CIV_INSIGHT_TREND_JSON = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_insight_trend_v211.json"
)


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, _to_float(v, 0.0)))


def _seed_traits(i: int) -> Dict[str, Any]:
    templates = [
        {"name": "depth_recover", "depth_heavy": True, "reset_heavy": False, "conservative": False},
        {"name": "balanced", "depth_heavy": False, "reset_heavy": False, "conservative": False},
        {"name": "reset_guard", "depth_heavy": False, "reset_heavy": True, "conservative": False},
        {"name": "aggressive_depth", "depth_heavy": True, "reset_heavy": True, "conservative": False},
        {"name": "conservative", "depth_heavy": False, "reset_heavy": False, "conservative": True},
    ]
    return dict(templates[i % len(templates)])


def _init_population(population: int) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for i in range(max(2, int(population))):
        bid = f"B{i + 1:03d}"
        out[bid] = {
            "traits": _seed_traits(i),
            "weight": 0.5,
            "runs": 0,
            "selected": 0,
            "avg_score": 0.0,
        }
    return out


def _read_state(path: Path, population: int) -> Dict[str, Any]:
    obj = _read_json(path)
    if not obj:
        return {
            "version": "v2.0",
            "generation": 0,
            "population_size": max(2, int(population)),
            "branches": _init_population(population),
            "driver_affinity": {},
            "next_branch_index": max(2, int(population)) + 1,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    branches = obj.get("branches", {})
    if not isinstance(branches, dict) or not branches:
        branches = _init_population(population)
    obj["version"] = "v2.0"
    obj["branches"] = branches
    obj["generation"] = int(_to_float(obj.get("generation", 0), 0))
    obj["population_size"] = max(2, int(_to_float(obj.get("population_size", population), population)))
    obj["next_branch_index"] = int(_to_float(obj.get("next_branch_index", len(branches) + 1), len(branches) + 1))
    if not isinstance(obj.get("driver_affinity"), dict):
        obj["driver_affinity"] = {}
    return obj


def _branch_drift_profile(*, traits: Dict[str, Any], order_index: int) -> List[float]:
    base = [0.83, 0.60, 0.45, 0.41, 0.39]
    if bool(traits.get("conservative", False)):
        base = [x - 0.01 for x in base]
    if bool(traits.get("depth_heavy", False)):
        base = [base[0] + 0.02, base[1] - 0.03, base[2] - 0.02, base[3] - 0.015, base[4] - 0.01]
    if bool(traits.get("reset_heavy", False)):
        base = [base[0] + 0.015, base[1] - 0.02, base[2] - 0.025, base[3] - 0.02, base[4] - 0.015]
    jitter = (order_index % 5) * 0.003
    return [max(0.0, min(1.0, x + jitter)) for x in base]


def _branch_contradiction_profile(*, traits: Dict[str, Any]) -> List[int]:
    if bool(traits.get("reset_heavy", False)):
        return [1, 0, 0, 0, 0]
    if bool(traits.get("aggressive", False)):
        return [1, 1, 0, 0, 0]
    return [0, 0, 0, 0, 0]


def _evolution_net(weight: float, mean_weight: float) -> float:
    return max(-0.12, min(0.12, (weight - mean_weight) * 0.25))


def _driver_affinity_net(
    *,
    driver_affinity: Dict[str, Any],
    active_drivers: List[str],
    branch_id: str,
    branch_ids: List[str],
) -> Dict[str, Any]:
    if not active_drivers:
        return {"net": 0.0, "reasons": []}
    contributions: List[float] = []
    reasons: List[str] = []
    for d in active_drivers:
        amap = driver_affinity.get(str(d), {})
        if not isinstance(amap, dict):
            continue
        ws: List[float] = []
        for bid in branch_ids:
            row = amap.get(bid, {})
            w = _clamp01(_to_float(row.get("weight", 0.5), 0.5) if isinstance(row, dict) else 0.5)
            ws.append(w)
        if not ws:
            continue
        mean_w = sum(ws) / float(len(ws))
        brow = amap.get(branch_id, {})
        bw = _clamp01(_to_float(brow.get("weight", 0.5), 0.5) if isinstance(brow, dict) else 0.5)
        c = (bw - mean_w) * 0.20
        contributions.append(c)
        if abs(c) > 1e-9:
            reasons.append(f"driver_affinity:{d}:{c:+.4f}")
    if not contributions:
        return {"net": 0.0, "reasons": []}
    net = sum(contributions) / float(len(contributions))
    return {"net": max(-0.10, min(0.10, net)), "reasons": reasons}


def _civilization_net(
    *,
    traits: Dict[str, Any],
    policy: Dict[str, Any],
    civilization_insight: Dict[str, Any],
) -> Dict[str, Any]:
    p_civ = policy.get("civilization_insight", {}) if isinstance(policy.get("civilization_insight"), dict) else {}
    p_adj = policy.get("civilization_adjustments", {}) if isinstance(policy.get("civilization_adjustments"), dict) else {}
    i_metrics = (
        civilization_insight.get("metrics", {})
        if isinstance(civilization_insight.get("metrics"), dict)
        else {}
    )
    i_flags = (
        civilization_insight.get("flags", [])
        if isinstance(civilization_insight.get("flags"), list)
        else []
    )
    i_status = str(civilization_insight.get("status", "healthy"))

    diversity_risk = _clamp01(_to_float(p_civ.get("diversity_risk", 0.0), 0.0))
    bias_risk = _clamp01(_to_float(p_civ.get("bias_risk", 0.0), 0.0))
    pressure_risk = _clamp01(_to_float(p_civ.get("pressure_risk", 0.0), 0.0))
    stability = _clamp01(_to_float(p_civ.get("overall_stability", 1.0), 1.0))
    if not p_civ:
        diversity_ratio = _to_float(i_metrics.get("diversity_ratio", 0.7), 0.7)
        specialization = max(
            _to_float(i_metrics.get("depth_heavy_ratio", 0.0), 0.0),
            _to_float(i_metrics.get("reset_heavy_ratio", 0.0), 0.0),
            _to_float(i_metrics.get("conservative_ratio", 0.0), 0.0),
        )
        pressure = max(
            _to_float(i_metrics.get("dominance_gap", 0.0), 0.0),
            _to_float(i_metrics.get("selection_concentration", 0.0), 0.0),
        )
        diversity_risk = _clamp01((0.35 - diversity_ratio) / 0.35) if diversity_ratio < 0.35 else 0.0
        bias_risk = _clamp01((specialization - 0.65) / 0.35) if specialization > 0.65 else 0.0
        pressure_risk = _clamp01((pressure - 0.30) / 0.70) if pressure > 0.30 else 0.0
        if "low_diversity" in i_flags:
            diversity_risk = max(diversity_risk, 0.8)
        if "over_specialized" in i_flags:
            bias_risk = max(bias_risk, 0.8)
        if "dominance_risk" in i_flags or "stagnation_risk" in i_flags:
            pressure_risk = max(pressure_risk, 0.7)
        if i_status == "critical":
            diversity_risk = max(diversity_risk, 0.7)
            bias_risk = max(bias_risk, 0.7)
            pressure_risk = max(pressure_risk, 0.7)
        stability = _clamp01(1.0 - (0.40 * diversity_risk + 0.35 * bias_risk + 0.25 * pressure_risk))

    net = 0.08 * stability - 0.05 * diversity_risk - 0.05 * bias_risk - 0.04 * pressure_risk
    reasons: List[str] = [f"civilization_state:{i_status}"]
    if bias_risk >= 0.6:
        if bool(traits.get("conservative", False)):
            net += 0.03
            reasons.append("civ_bias_conservative_bonus")
        elif bool(traits.get("depth_heavy", False)) and bool(traits.get("reset_heavy", False)):
            net -= 0.02
            reasons.append("civ_bias_aggressive_penalty")
    if diversity_risk >= 0.6:
        if not bool(traits.get("depth_heavy", False)) and not bool(traits.get("reset_heavy", False)):
            net += 0.02
            reasons.append("civ_diversity_balanced_bonus")
        if bool(traits.get("conservative", False)):
            net -= 0.01
            reasons.append("civ_diversity_conservative_penalty")
    if pressure_risk >= 0.6 and bool(traits.get("depth_heavy", False)):
        net -= 0.02
        reasons.append("civ_pressure_depth_penalty")

    branch_bias = str(p_adj.get("branch_bias", "balanced"))
    mode = str(p_adj.get("mode", "normal"))
    if branch_bias == "conservative":
        if bool(traits.get("conservative", False)):
            net += 0.03
            reasons.append("policy_branch_bias_conservative")
        else:
            net -= 0.01
            reasons.append("policy_branch_bias_non_conservative")
    elif branch_bias == "exploratory":
        if not bool(traits.get("conservative", False)):
            net += 0.02
            reasons.append("policy_branch_bias_exploratory")
    if mode == "safe" and bool(traits.get("depth_heavy", False)) and bool(traits.get("reset_heavy", False)):
        net -= 0.03
        reasons.append("policy_mode_safe_penalty")

    return {"net": max(-0.12, min(0.12, net)), "reasons": reasons}


def _civilization_trend_net(
    *,
    traits: Dict[str, Any],
    civilization_insight_trend: Dict[str, Any],
) -> Dict[str, Any]:
    if not isinstance(civilization_insight_trend, dict) or not civilization_insight_trend:
        return {"net": 0.0, "reasons": []}

    trend_adjustments = (
        civilization_insight_trend.get("trend_adjustments", {})
        if isinstance(civilization_insight_trend.get("trend_adjustments"), dict)
        else {}
    )
    trend_flags = (
        civilization_insight_trend.get("trend_flags", [])
        if isinstance(civilization_insight_trend.get("trend_flags"), list)
        else []
    )
    slopes = (
        civilization_insight_trend.get("slopes_7d", {})
        if isinstance(civilization_insight_trend.get("slopes_7d"), dict)
        else {}
    )

    collapse_risk = _clamp01(_to_float(civilization_insight_trend.get("collapse_risk", 0.0), 0.0))
    mode = str(trend_adjustments.get("mode", "normal"))
    branch_bias = str(trend_adjustments.get("branch_bias", "balanced"))
    slope_stability = _to_float(slopes.get("overall_stability", 0.0), 0.0)
    slope_diversity = _to_float(slopes.get("diversity_risk", 0.0), 0.0)
    slope_bias = _to_float(slopes.get("bias_risk", 0.0), 0.0)

    net = 0.0
    reasons: List[str] = [f"civ_trend_collapse:{collapse_risk:.3f}"]

    if branch_bias == "conservative":
        if bool(traits.get("conservative", False)):
            net += 0.03
            reasons.append("trend_bias_conservative_bonus")
        else:
            net -= 0.01
            reasons.append("trend_bias_non_conservative_penalty")
    elif branch_bias == "exploratory":
        if not bool(traits.get("conservative", False)):
            net += 0.02
            reasons.append("trend_bias_exploratory_bonus")
    else:
        if not bool(traits.get("depth_heavy", False)) and not bool(traits.get("reset_heavy", False)):
            net += 0.01
            reasons.append("trend_bias_balanced_bonus")

    if mode == "safe":
        if bool(traits.get("depth_heavy", False)) and bool(traits.get("reset_heavy", False)):
            net -= 0.03
            reasons.append("trend_safe_aggressive_penalty")
        elif bool(traits.get("conservative", False)):
            net += 0.01
            reasons.append("trend_safe_conservative_bonus")

    if "divergence" in trend_flags:
        if bool(traits.get("conservative", False)):
            net += 0.02
            reasons.append("trend_divergence_conservative_bonus")
        elif bool(traits.get("depth_heavy", False)):
            net -= 0.02
            reasons.append("trend_divergence_depth_penalty")
    if "risk_up" in trend_flags and "stability_down" in trend_flags:
        if bool(traits.get("reset_heavy", False)):
            net += 0.015
            reasons.append("trend_risk_reset_bonus")

    if slope_stability < -0.04 and bool(traits.get("conservative", False)):
        net += 0.01
        reasons.append("trend_stability_drop_conservative_bonus")
    if slope_diversity > 0.03 and bool(traits.get("conservative", False)):
        net -= 0.01
        reasons.append("trend_diversity_risk_conservative_penalty")
    if slope_bias > 0.03 and bool(traits.get("conservative", False)):
        net += 0.01
        reasons.append("trend_bias_risk_conservative_bonus")

    net += (-0.05 * collapse_risk) if bool(traits.get("depth_heavy", False)) else (0.02 * (1.0 - collapse_risk))
    return {"net": max(-0.12, min(0.12, net)), "reasons": reasons}


def _update_driver_affinity(
    *,
    state: Dict[str, Any],
    results: List[Dict[str, Any]],
    selected_branch_id: str,
    active_drivers: List[str],
) -> None:
    if not active_drivers:
        return
    affinity = state.get("driver_affinity", {})
    if not isinstance(affinity, dict):
        affinity = {}
    by_id = {str(x.get("branch_id", "")): x for x in results if isinstance(x, dict)}
    alpha = 0.35
    selected_bonus = 0.06
    decay = 0.01
    success_threshold = 0.78
    branch_ids = [str(x.get("branch_id", "")) for x in results]
    for d in [str(x) for x in active_drivers]:
        amap = affinity.get(d, {})
        if not isinstance(amap, dict):
            amap = {}
        for bid in branch_ids:
            row = amap.get(bid, {})
            if not isinstance(row, dict):
                row = {}
            current = _clamp01(_to_float(row.get("weight", 0.5), 0.5))
            result = by_id.get(bid, {})
            score = _clamp01(_to_float(result.get("score", 0.0), 0.0))
            selected = bid == selected_branch_id
            target = (1.0 - alpha) * current + alpha * score + (selected_bonus if selected else -decay)
            row["weight"] = _clamp01(target)
            row["hits"] = int(_to_float(row.get("hits", 0), 0)) + 1
            row["success"] = int(_to_float(row.get("success", 0), 0)) + (1 if selected and score >= success_threshold else 0)
            amap[bid] = row
        affinity[d] = amap
    state["driver_affinity"] = affinity


def _mutate_traits(parent_traits: Dict[str, Any], mutation_seed: int) -> Dict[str, Any]:
    t = dict(parent_traits)
    mode = mutation_seed % 3
    if mode == 0:
        t["conservative"] = not bool(t.get("conservative", False))
    elif mode == 1:
        t["depth_heavy"] = not bool(t.get("depth_heavy", False))
    else:
        t["reset_heavy"] = not bool(t.get("reset_heavy", False))
    name = str(t.get("name", "branch"))
    t["name"] = f"{name}_m{mode}"
    return t


def _select_survivors(results: List[Dict[str, Any]], survivors: int) -> List[Dict[str, Any]]:
    k = max(1, min(len(results), int(survivors)))
    ranked = sorted(results, key=lambda x: _to_float(x.get("score", 0.0), 0.0), reverse=True)
    return ranked[:k]


def _rebuild_population(
    *,
    state: Dict[str, Any],
    results: List[Dict[str, Any]],
    population: int,
    survivors: int,
) -> Dict[str, Any]:
    pop_size = max(2, int(population))
    survivors_rows = _select_survivors(results, survivors)
    new_branches: Dict[str, Dict[str, Any]] = {}
    for row in survivors_rows:
        bid = str(row.get("branch_id"))
        if bid:
            new_branches[bid] = {
                "traits": row.get("traits", {}),
                "weight": _clamp01(_to_float(row.get("next_weight", row.get("weight", 0.5)), 0.5)),
                "runs": int(_to_float(row.get("runs", 0), 0)),
                "selected": int(_to_float(row.get("selected", 0), 0)),
                "avg_score": _clamp01(_to_float(row.get("avg_score", 0.0), 0.0)),
            }

    next_index = int(_to_float(state.get("next_branch_index", pop_size + 1), pop_size + 1))
    while len(new_branches) < pop_size:
        parent = survivors_rows[(len(new_branches) - len(survivors_rows)) % len(survivors_rows)]
        ptraits = parent.get("traits", {}) if isinstance(parent.get("traits"), dict) else {}
        traits = _mutate_traits(ptraits, mutation_seed=next_index)
        bid = f"B{next_index:03d}"
        next_index += 1
        new_branches[bid] = {
            "traits": traits,
            "weight": _clamp01(_to_float(parent.get("next_weight", 0.5), 0.5) * 0.95),
            "runs": 0,
            "selected": 0,
            "avg_score": 0.0,
        }
    state["branches"] = new_branches
    state["next_branch_index"] = next_index
    return state


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def run_parallel_convergence_v20(
    *,
    plan_json: Path,
    output_json: Path,
    history_jsonl: Path,
    compare_json: Path,
    self_heal_policy_json: Path,
    drift_forecast_json: Path,
    civilization_state_json: Path,
    civilization_insight_json: Path,
    civilization_insight_trend_json: Path,
    branches: int = 10,
    survivors: int = 4,
) -> Dict[str, Any]:
    plan = _read_json(plan_json)
    policy = _read_json(self_heal_policy_json)
    drift_forecast = _read_json(drift_forecast_json)
    civilization_insight = _read_json(civilization_insight_json)
    civilization_insight_trend = _read_json(civilization_insight_trend_json)
    active_drivers = [str(x) for x in drift_forecast.get("drivers", [])] if isinstance(drift_forecast.get("drivers"), list) else []
    decision_trace = plan.get("decision_trace", {}) if isinstance(plan.get("decision_trace"), dict) else {}
    prompt = str(plan.get("summary") or decision_trace.get("reason") or "NoStall parallel civilization")

    state = _read_state(civilization_state_json, population=branches)
    prev_generation = int(_to_float(state.get("generation", 0), 0))
    pop = state.get("branches", {})
    if not isinstance(pop, dict) or not pop:
        pop = _init_population(branches)
        state["branches"] = pop
    branch_ids = list(pop.keys())[: max(2, int(branches))]
    # If state has fewer branches than requested, fill up using seed traits.
    while len(branch_ids) < max(2, int(branches)):
        next_idx = int(_to_float(state.get("next_branch_index", len(pop) + 1), len(pop) + 1))
        bid = f"B{next_idx:03d}"
        state["next_branch_index"] = next_idx + 1
        pop[bid] = {"traits": _seed_traits(next_idx), "weight": 0.5, "runs": 0, "selected": 0, "avg_score": 0.0}
        branch_ids.append(bid)

    weights = [_clamp01(_to_float((pop.get(bid, {}) or {}).get("weight", 0.5), 0.5)) for bid in branch_ids]
    mean_weight = sum(weights) / float(len(weights) or 1)
    driver_affinity = state.get("driver_affinity", {}) if isinstance(state.get("driver_affinity"), dict) else {}

    results: List[Dict[str, Any]] = []
    for idx, bid in enumerate(branch_ids):
        brow = pop.get(bid, {}) if isinstance(pop.get(bid), dict) else {}
        traits = brow.get("traits", {}) if isinstance(brow.get("traits"), dict) else _seed_traits(idx)
        drifts = iter(_branch_drift_profile(traits=traits, order_index=idx))
        contradictions = iter(_branch_contradiction_profile(traits=traits))
        context = {
            "prompt": prompt,
            "convergence_max_iter": 5,
            "drift_threshold": 0.4,
            "delta_drift_eps": 0.01,
            "coherence_threshold": 0.8,
            "coherence_evaluator": lambda *_: 0.92,
            "drift_evaluator": lambda *_: next(drifts),
            "contradiction_evaluator": lambda *_: next(contradictions),
        }
        llm_counter = {"n": 0}

        def llm_fn(base_prompt: str) -> str:
            llm_counter["n"] += 1
            return f"{base_prompt} :: {bid}-refine-{llm_counter['n']}"

        loop = ReasoningFilterLoop(mode="converge_v01")
        result = loop.run(context, llm_fn)
        conv = result.get("convergence_result", {}) if isinstance(result, dict) else {}
        rows = conv.get("trace", []) if isinstance(conv.get("trace"), list) else []
        rows = [r for r in rows if isinstance(r, dict)]
        kpi = _compute_stability_from_rows(rows)
        base_score = (
            0.70 * _to_float(kpi.get("stability_score", 0.0), 0.0)
            + 0.20 * _to_float(kpi.get("final_quality_score", 0.0), 0.0)
            + 0.10 * (1.0 if bool(conv.get("converged", False)) else 0.0)
        )
        policy_adj = _compute_policy_adjustment(traits=traits, policy=policy, active_drivers=active_drivers)
        weight = _clamp01(_to_float(brow.get("weight", 0.5), 0.5))
        evo_net = _evolution_net(weight, mean_weight)
        driver_adj = _driver_affinity_net(
            driver_affinity=driver_affinity,
            active_drivers=active_drivers,
            branch_id=bid,
            branch_ids=branch_ids,
        )
        civ_adj = _civilization_net(traits=traits, policy=policy, civilization_insight=civilization_insight)
        civ_trend_adj = _civilization_trend_net(
            traits=traits,
            civilization_insight_trend=civilization_insight_trend,
        )
        score = max(
            0.0,
            min(
                1.0,
                base_score
                + _to_float(policy_adj.get("net", 0.0), 0.0)
                + evo_net
                + _to_float(driver_adj.get("net", 0.0), 0.0)
                + _to_float(civ_adj.get("net", 0.0), 0.0)
                + _to_float(civ_trend_adj.get("net", 0.0), 0.0),
            ),
        )
        runs = int(_to_float(brow.get("runs", 0), 0)) + 1
        prev_avg = _clamp01(_to_float(brow.get("avg_score", 0.0), 0.0))
        next_avg = _clamp01(((prev_avg * float(runs - 1)) + score) / float(runs))
        next_weight = _clamp01((1.0 - 0.45) * weight + 0.45 * score - 0.01)
        results.append(
            {
                "branch_id": bid,
                "branch": idx + 1,
                "traits": traits,
                "score": score,
                "score_breakdown": {
                    "base": base_score,
                    "policy_net": _to_float(policy_adj.get("net", 0.0), 0.0),
                    "evolution_net": evo_net,
                    "driver_affinity_net": _to_float(driver_adj.get("net", 0.0), 0.0),
                    "civilization_net": _to_float(civ_adj.get("net", 0.0), 0.0),
                    "civilization_trend_net": _to_float(civ_trend_adj.get("net", 0.0), 0.0),
                },
                "policy_reasons": policy_adj.get("reasons", []),
                "driver_affinity_reasons": driver_adj.get("reasons", []),
                "civilization_reasons": civ_adj.get("reasons", []),
                "civilization_trend_reasons": civ_trend_adj.get("reasons", []),
                "evolution": {"weight": weight, "mean_weight": mean_weight},
                "converged": bool(conv.get("converged", False)),
                "iterations": int(conv.get("iterations", len(rows)) or len(rows)),
                "kpi": kpi,
                "result": result,
                "runs": runs,
                "selected": int(_to_float(brow.get("selected", 0), 0)),
                "avg_score": next_avg,
                "next_weight": next_weight,
            }
        )

    selected = max(results, key=lambda x: _to_float(x.get("score", 0.0), 0.0))
    selected_id = str(selected.get("branch_id", ""))
    selected_result = selected.get("result", {}) if isinstance(selected.get("result"), dict) else {}
    selected_conv = selected_result.get("convergence_result", {}) if isinstance(selected_result.get("convergence_result"), dict) else {}
    selected_trace = selected_conv.get("trace", []) if isinstance(selected_conv.get("trace"), list) else []
    final_output = str(selected_result.get("output", ""))

    for r in results:
        if str(r.get("branch_id", "")) == selected_id:
            r["selected"] = int(_to_float(r.get("selected", 0), 0)) + 1
            r["next_weight"] = _clamp01(_to_float(r.get("next_weight", 0.5), 0.5) + 0.05)
        else:
            r["next_weight"] = _clamp01(_to_float(r.get("next_weight", 0.5), 0.5))

    _update_driver_affinity(
        state=state,
        results=results,
        selected_branch_id=selected_id,
        active_drivers=active_drivers,
    )
    state["generation"] = prev_generation + 1
    state["population_size"] = max(2, int(branches))
    state = _rebuild_population(state=state, results=results, population=branches, survivors=survivors)
    state["updated_at"] = datetime.now(timezone.utc).isoformat()
    _write_json(civilization_state_json, state)

    trace_payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": "converge_v20_civilization_selected",
        "parallel": {
            "version": "v2.0",
            "branches": max(2, int(branches)),
            "survivors": max(1, min(int(survivors), max(2, int(branches)))),
            "generation_before": prev_generation,
            "generation_after": int(state.get("generation", prev_generation + 1)),
            "selected_branch": int(selected.get("branch", 1)),
            "selected_branch_id": selected_id,
            "selected_score": _to_float(selected.get("score", 0.0), 0.0),
        },
        "prompt_excerpt": (prompt[:160] + "...") if len(prompt) > 160 else prompt,
        "iterations": selected_trace,
        "converged": bool(selected_conv.get("converged", False)),
        "iterations_count": int(selected_conv.get("iterations", len(selected_trace)) or len(selected_trace)),
        "final_output_excerpt": (final_output[:400] + "...") if len(final_output) > 400 else final_output,
    }
    _write_json(output_json, trace_payload)

    survivors_rows = _select_survivors(results, survivors)
    compare_payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v2.0",
        "policy_context": {
            "policy_version": str(policy.get("version", "")) if isinstance(policy, dict) else "",
            "active_drivers": active_drivers,
            "policy_path": str(self_heal_policy_json),
            "drift_forecast_path": str(drift_forecast_json),
            "civilization_state_path": str(civilization_state_json),
            "civilization_insight_path": str(civilization_insight_json),
            "civilization_insight_trend_path": str(civilization_insight_trend_json),
        },
        "civilization": {
            "generation_before": prev_generation,
            "generation_after": int(state.get("generation", prev_generation + 1)),
            "population_size": max(2, int(branches)),
            "survivor_ids": [str(x.get("branch_id", "")) for x in survivors_rows],
            "selected_branch_id": selected_id,
        },
        "branches": [
            {
                "branch": int(x.get("branch", 0)),
                "branch_id": str(x.get("branch_id", "")),
                "score": _to_float(x.get("score", 0.0), 0.0),
                "score_breakdown": x.get("score_breakdown", {}),
                "traits": x.get("traits", {}),
                "policy_reasons": x.get("policy_reasons", []),
                "driver_affinity_reasons": x.get("driver_affinity_reasons", []),
                "civilization_reasons": x.get("civilization_reasons", []),
                "civilization_trend_reasons": x.get("civilization_trend_reasons", []),
                "evolution": x.get("evolution", {}),
                "converged": bool(x.get("converged", False)),
                "iterations": int(x.get("iterations", 0)),
                "kpi": x.get("kpi", {}),
            }
            for x in results
        ],
        "selected_branch": int(selected.get("branch", 1)),
        "selected_score": _to_float(selected.get("score", 0.0), 0.0),
    }
    _write_json(compare_json, compare_payload)
    _append_trace_history(history_jsonl=history_jsonl, output_json=output_json, conv=selected_conv)
    return {
        "selected_branch": int(selected.get("branch", 1)),
        "selected_branch_id": selected_id,
        "selected_score": _to_float(selected.get("score", 0.0), 0.0),
        "generation_after": int(state.get("generation", prev_generation + 1)),
        "stabilized": bool(selected_result.get("stabilized", False)),
        "loops_used": int(selected_result.get("loops_used", 0) or 0),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Parallel Civilization converge runner (v2.0).")
    p.add_argument("--plan-json", default=str(DEFAULT_PLAN_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_TRACE_JSON))
    p.add_argument("--history-jsonl", default=str(DEFAULT_TRACE_HISTORY_JSONL))
    p.add_argument("--compare-json", default=str(DEFAULT_COMPARE_JSON))
    p.add_argument("--self-heal-policy-json", default=str(DEFAULT_SELF_HEAL_POLICY_JSON))
    p.add_argument("--drift-forecast-json", default=str(DEFAULT_DRIFT_FORECAST_JSON))
    p.add_argument("--civilization-state-json", default=str(DEFAULT_CIV_STATE_JSON))
    p.add_argument("--civilization-insight-json", default=str(DEFAULT_CIV_INSIGHT_JSON))
    p.add_argument("--civilization-insight-trend-json", default=str(DEFAULT_CIV_INSIGHT_TREND_JSON))
    p.add_argument("--branches", type=int, default=10)
    p.add_argument("--survivors", type=int, default=4)
    args = p.parse_args()

    result = run_parallel_convergence_v20(
        plan_json=Path(args.plan_json),
        output_json=Path(args.output_json),
        history_jsonl=Path(args.history_jsonl),
        compare_json=Path(args.compare_json),
        self_heal_policy_json=Path(args.self_heal_policy_json),
        drift_forecast_json=Path(args.drift_forecast_json),
        civilization_state_json=Path(args.civilization_state_json),
        civilization_insight_json=Path(args.civilization_insight_json),
        civilization_insight_trend_json=Path(args.civilization_insight_trend_json),
        branches=max(2, int(args.branches)),
        survivors=max(1, int(args.survivors)),
    )
    print(f"convergence_trace_json={Path(args.output_json)}")
    print(f"convergence_trace_history_jsonl={Path(args.history_jsonl)}")
    print(f"convergence_parallel_compare_json={Path(args.compare_json)}")
    print(f"convergence_parallel_civilization_state_json={Path(args.civilization_state_json)}")
    print(f"parallel_selected_branch={int(result.get('selected_branch', 1))}")
    print(f"parallel_selected_branch_id={str(result.get('selected_branch_id', ''))}")
    print(f"parallel_selected_score={_to_float(result.get('selected_score', 0.0), 0.0):.6f}")
    print(f"parallel_generation_after={int(result.get('generation_after', 0))}")
    print(f"convergence_stabilized={str(bool(result.get('stabilized', False))).lower()}")
    print(f"convergence_loops_used={int(result.get('loops_used', 0) or 0)}")


if __name__ == "__main__":
    main()
