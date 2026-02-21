from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .reasoning_filter_loop import ReasoningFilterLoop


DEFAULT_PLAN_JSON = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_TRACE_JSON = Path("no_stall/reasoning/output/convergence_trace_v01.json")
DEFAULT_TRACE_HISTORY_JSONL = Path("no_stall/reasoning/output/convergence_trace_history_v01.jsonl")
DEFAULT_COMPARE_JSON = Path("no_stall/reasoning/output/convergence_parallel_compare_v10.json")
DEFAULT_SELF_HEAL_POLICY_JSON = Path("no_stall/reasoning/output/convergence_self_heal_policy_v063.json")
DEFAULT_DRIFT_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_BRANCH_STATE_JSON = Path("no_stall/reasoning/output/convergence_parallel_branch_state_v14.json")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _compute_stability_from_rows(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    if not rows:
        return {
            "stability_score": 0.0,
            "steps_score": 0.0,
            "final_quality_score": 0.0,
            "monotonicity_score": 0.0,
            "variance_score": 0.0,
            "contradiction_score": 0.0,
        }
    n = float(len(rows))
    drifts = [max(0.0, min(1.0, _to_float(r.get("drift", 1.0), 1.0))) for r in rows]
    coherences = [max(0.0, min(1.0, _to_float(r.get("coherence", 0.0), 0.0))) for r in rows]
    contradictions = [int(r.get("contradiction_count", 0) or 0) for r in rows]

    steps_score = 1.0 - min(max((n - 1.0) / 7.0, 0.0), 1.0)
    final_drift = drifts[-1]
    final_coherence = coherences[-1]
    final_contradiction = max(0, contradictions[-1])
    final_quality_score = (
        0.45 * (1.0 - final_drift)
        + 0.45 * final_coherence
        + 0.10 * (1.0 if final_contradiction == 0 else 0.0)
    )

    pairs = max(1.0, n - 1.0)
    drift_decrease_count = 0.0
    coh_increase_count = 0.0
    for i in range(1, len(drifts)):
        if drifts[i] <= drifts[i - 1]:
            drift_decrease_count += 1.0
    for i in range(1, len(coherences)):
        if coherences[i] >= coherences[i - 1]:
            coh_increase_count += 1.0
    monotonicity_score = 0.5 * (drift_decrease_count / pairs) + 0.5 * (coh_increase_count / pairs)

    k = min(3, len(drifts))
    tail = drifts[-k:]
    tail_mean = sum(tail) / float(k)
    tail_var = sum((x - tail_mean) ** 2 for x in tail) / float(k)
    variance_score = 1.0 - min(max(tail_var / 0.02, 0.0), 1.0)

    contradiction_ratio = sum(1.0 for c in contradictions if c > 0) / n
    contradiction_score = 1.0 - min(max(contradiction_ratio, 0.0), 1.0)

    stability_score = (
        0.20 * steps_score
        + 0.30 * final_quality_score
        + 0.20 * monotonicity_score
        + 0.15 * variance_score
        + 0.15 * contradiction_score
    )
    return {
        "stability_score": max(0.0, min(1.0, stability_score)),
        "steps_score": steps_score,
        "final_quality_score": final_quality_score,
        "monotonicity_score": monotonicity_score,
        "variance_score": variance_score,
        "contradiction_score": contradiction_score,
    }


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, _to_float(v, 0.0)))


def _default_branch_state(count: int) -> Dict[str, Any]:
    branches: Dict[str, Dict[str, Any]] = {}
    for i in range(1, max(2, int(count)) + 1):
        branches[str(i)] = {
            "weight": 0.5,
            "runs": 0,
            "selected": 0,
            "avg_score": 0.0,
        }
    return {
        "version": "v1.4",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "branches": branches,
        "driver_affinity": {},
    }


def _read_branch_state(path: Path, count: int) -> Dict[str, Any]:
    payload = _read_json(path)
    if not payload:
        return _default_branch_state(count)
    branches = payload.get("branches", {})
    if not isinstance(branches, dict):
        return _default_branch_state(count)
    for i in range(1, max(2, int(count)) + 1):
        k = str(i)
        if not isinstance(branches.get(k), dict):
            branches[k] = {"weight": 0.5, "runs": 0, "selected": 0, "avg_score": 0.0}
        row = branches[k]
        row["weight"] = _clamp01(_to_float(row.get("weight", 0.5), 0.5))
        row["runs"] = int(_to_float(row.get("runs", 0), 0))
        row["selected"] = int(_to_float(row.get("selected", 0), 0))
        row["avg_score"] = _clamp01(_to_float(row.get("avg_score", 0.0), 0.0))
    affinity = payload.get("driver_affinity", {})
    if not isinstance(affinity, dict):
        affinity = {}
    normalized_affinity: Dict[str, Dict[str, Any]] = {}
    for driver, amap in affinity.items():
        if not isinstance(amap, dict):
            continue
        row_map: Dict[str, Any] = {}
        for i in range(1, max(2, int(count)) + 1):
            k = str(i)
            v = amap.get(k, {})
            if not isinstance(v, dict):
                v = {}
            row_map[k] = {
                "weight": _clamp01(_to_float(v.get("weight", 0.5), 0.5)),
                "hits": int(_to_float(v.get("hits", 0), 0)),
                "success": int(_to_float(v.get("success", 0), 0)),
            }
        normalized_affinity[str(driver)] = row_map
    payload["driver_affinity"] = normalized_affinity
    payload["branches"] = branches
    payload["version"] = "v1.4"
    return payload


def _branch_evolution_adjustment(*, branch_state: Dict[str, Any], branch: int, count: int) -> Dict[str, float]:
    branches = branch_state.get("branches", {}) if isinstance(branch_state.get("branches"), dict) else {}
    active_weights: List[float] = []
    for i in range(1, max(2, int(count)) + 1):
        row = branches.get(str(i), {})
        w = _to_float(row.get("weight", 0.5), 0.5) if isinstance(row, dict) else 0.5
        active_weights.append(_clamp01(w))
    mean_w = sum(active_weights) / float(len(active_weights) or 1)
    row = branches.get(str(int(branch)), {})
    branch_w = _clamp01(_to_float(row.get("weight", 0.5), 0.5) if isinstance(row, dict) else 0.5)
    net = (branch_w - mean_w) * 0.25
    net = max(-0.12, min(0.12, net))
    return {"net": net, "weight": branch_w, "mean_weight": mean_w}


def _driver_affinity_adjustment(
    *,
    branch_state: Dict[str, Any],
    active_drivers: List[str],
    branch: int,
    count: int,
) -> Dict[str, Any]:
    if not active_drivers:
        return {"net": 0.0, "reasons": []}
    affinity = (
        branch_state.get("driver_affinity", {})
        if isinstance(branch_state.get("driver_affinity"), dict)
        else {}
    )
    contributions: List[float] = []
    reasons: List[str] = []
    for d in active_drivers:
        amap = affinity.get(str(d), {})
        if not isinstance(amap, dict):
            continue
        weights: List[float] = []
        for i in range(1, max(2, int(count)) + 1):
            row = amap.get(str(i), {})
            if not isinstance(row, dict):
                row = {}
            weights.append(_clamp01(_to_float(row.get("weight", 0.5), 0.5)))
        if not weights:
            continue
        mean_w = sum(weights) / float(len(weights))
        brow = amap.get(str(int(branch)), {})
        bw = (
            _clamp01(_to_float(brow.get("weight", 0.5), 0.5))
            if isinstance(brow, dict)
            else 0.5
        )
        contrib = (bw - mean_w) * 0.20
        contributions.append(contrib)
        if abs(contrib) > 1e-9:
            reasons.append(f"driver_affinity:{d}:{contrib:+.4f}")
    if not contributions:
        return {"net": 0.0, "reasons": []}
    net = sum(contributions) / float(len(contributions))
    net = max(-0.10, min(0.10, net))
    return {"net": net, "reasons": reasons}


def _update_branch_state(
    *,
    branch_state: Dict[str, Any],
    branch_results: List[Dict[str, Any]],
    selected_branch: int,
    count: int,
) -> Dict[str, Any]:
    branches = branch_state.get("branches", {}) if isinstance(branch_state.get("branches"), dict) else {}
    alpha = 0.45
    selected_bonus = 0.05
    non_selected_decay = 0.01
    for i in range(1, max(2, int(count)) + 1):
        k = str(i)
        if not isinstance(branches.get(k), dict):
            branches[k] = {"weight": 0.5, "runs": 0, "selected": 0, "avg_score": 0.0}
    by_branch = {int(x.get("branch", 0)): x for x in branch_results if isinstance(x, dict)}
    for i in range(1, max(2, int(count)) + 1):
        row = branches[str(i)]
        current = _clamp01(_to_float(row.get("weight", 0.5), 0.5))
        result = by_branch.get(i, {})
        score = _clamp01(_to_float(result.get("score", 0.0), 0.0))
        selected = i == int(selected_branch)
        target = (1.0 - alpha) * current + alpha * score + (selected_bonus if selected else -non_selected_decay)
        row["weight"] = _clamp01(target)
        runs = int(_to_float(row.get("runs", 0), 0)) + 1
        row["runs"] = runs
        if selected:
            row["selected"] = int(_to_float(row.get("selected", 0), 0)) + 1
        prev_avg = _clamp01(_to_float(row.get("avg_score", 0.0), 0.0))
        row["avg_score"] = _clamp01(((prev_avg * float(runs - 1)) + score) / float(runs))
    branch_state["version"] = "v1.4"
    branch_state["updated_at"] = datetime.now(timezone.utc).isoformat()
    branch_state["last_selected_branch"] = int(selected_branch)
    branch_state["branches"] = branches
    return branch_state


def _update_driver_affinity(
    *,
    branch_state: Dict[str, Any],
    branch_results: List[Dict[str, Any]],
    selected_branch: int,
    active_drivers: List[str],
    count: int,
) -> Dict[str, Any]:
    if not active_drivers:
        return branch_state
    affinity = (
        branch_state.get("driver_affinity", {})
        if isinstance(branch_state.get("driver_affinity"), dict)
        else {}
    )
    by_branch = {int(x.get("branch", 0)): x for x in branch_results if isinstance(x, dict)}
    alpha = 0.35
    selected_bonus = 0.06
    decay = 0.01
    success_threshold = 0.78
    for d in [str(x) for x in active_drivers]:
        amap = affinity.get(d, {})
        if not isinstance(amap, dict):
            amap = {}
        for i in range(1, max(2, int(count)) + 1):
            k = str(i)
            row = amap.get(k, {})
            if not isinstance(row, dict):
                row = {}
            current = _clamp01(_to_float(row.get("weight", 0.5), 0.5))
            r = by_branch.get(i, {})
            score = _clamp01(_to_float(r.get("score", 0.0), 0.0))
            selected = i == int(selected_branch)
            target = (1.0 - alpha) * current + alpha * score + (selected_bonus if selected else -decay)
            row["weight"] = _clamp01(target)
            row["hits"] = int(_to_float(row.get("hits", 0), 0)) + 1
            if selected and score >= success_threshold:
                row["success"] = int(_to_float(row.get("success", 0), 0)) + 1
            else:
                row["success"] = int(_to_float(row.get("success", 0), 0))
            amap[k] = row
        affinity[d] = amap
    branch_state["driver_affinity"] = affinity
    return branch_state


def _write_branch_state(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _branch_traits(branch_index: int) -> Dict[str, Any]:
    # v1.2: branchごとに治療戦略の性格を持たせ、policy連動で選別する。
    profiles = [
        {"name": "depth_recover", "depth_heavy": True, "reset_heavy": False, "conservative": False},
        {"name": "balanced", "depth_heavy": False, "reset_heavy": False, "conservative": False},
        {"name": "reset_guard", "depth_heavy": False, "reset_heavy": True, "conservative": False},
        {"name": "aggressive_depth", "depth_heavy": True, "reset_heavy": True, "conservative": False},
        {"name": "conservative", "depth_heavy": False, "reset_heavy": False, "conservative": True},
    ]
    return profiles[branch_index % len(profiles)]


def _compute_policy_adjustment(
    *,
    traits: Dict[str, Any],
    policy: Dict[str, Any],
    active_drivers: List[str],
) -> Dict[str, Any]:
    rec = policy.get("recommended_policy", {}) if isinstance(policy.get("recommended_policy"), dict) else {}
    driver_policy = policy.get("driver_policy", {}) if isinstance(policy.get("driver_policy"), dict) else {}
    over_treatment_risk = str(policy.get("over_treatment_risk", "low"))

    depth_bias = max(0.0, min(1.0, _to_float(rec.get("depth_boost_bias", 0.5), 0.5)))
    reset_pref = max(0.0, min(1.0, _to_float(rec.get("reset_preference", 0.3), 0.3)))
    rerun_priority = max(0.0, min(1.0, _to_float(rec.get("rerun_priority", 0.7), 0.7)))

    bonus = 0.0
    penalty = 0.0
    reasons: List[str] = []

    if bool(traits.get("depth_heavy", False)):
        bonus += 0.08 * depth_bias
    if bool(traits.get("reset_heavy", False)):
        bonus += 0.08 * reset_pref
    if bool(traits.get("conservative", False)):
        bonus += 0.04 * (1.0 - max(depth_bias, reset_pref))

    if over_treatment_risk == "high":
        if bool(traits.get("depth_heavy", False)):
            penalty += 0.08
            reasons.append("over_treatment_depth_guard")
    elif over_treatment_risk == "medium":
        if bool(traits.get("depth_heavy", False)):
            penalty += 0.04
            reasons.append("over_treatment_depth_soft_guard")

    if rerun_priority <= 0.20 and not bool(traits.get("conservative", False)):
        penalty += 0.03
        reasons.append("policy_monitor_preferred")

    for d in active_drivers:
        dp = driver_policy.get(str(d), {})
        if not isinstance(dp, dict):
            continue
        if bool(dp.get("prefer_depth_boost2", False)):
            if bool(traits.get("depth_heavy", False)):
                bonus += 0.10
                reasons.append(f"driver:{d}:depth_match")
            elif bool(traits.get("conservative", False)):
                penalty += 0.03
                reasons.append(f"driver:{d}:depth_miss")
        if bool(dp.get("prefer_reset", False)):
            if bool(traits.get("reset_heavy", False)):
                bonus += 0.10
                reasons.append(f"driver:{d}:reset_match")
            else:
                penalty += 0.02
                reasons.append(f"driver:{d}:reset_miss")

    return {
        "bonus": bonus,
        "penalty": penalty,
        "net": bonus - penalty,
        "reasons": reasons,
        "over_treatment_risk": over_treatment_risk,
        "depth_boost_bias": depth_bias,
        "reset_preference": reset_pref,
        "rerun_priority": rerun_priority,
    }


def _append_trace_history(*, history_jsonl: Path, output_json: Path, conv: Dict[str, Any]) -> None:
    rows = conv.get("trace", []) if isinstance(conv.get("trace"), list) else []
    rows = [r for r in rows if isinstance(r, dict)]
    kpi = _compute_stability_from_rows(rows)
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "trace_path": str(output_json),
        "converged": bool(conv.get("converged", False)),
        "iterations_count": int(conv.get("iterations", len(rows)) or len(rows)),
        **kpi,
    }
    history_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with history_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _branch_drift_profile(branch_index: int) -> List[float]:
    # 低いほど安定。枝ごとに微差をつけて比較可能にする。
    profiles = [
        [0.84, 0.61, 0.46, 0.43, 0.42],
        [0.82, 0.56, 0.41, 0.39, 0.385],
        [0.79, 0.53, 0.39, 0.37, 0.365],
        [0.86, 0.64, 0.49, 0.46, 0.44],
        [0.81, 0.55, 0.40, 0.385, 0.38],
    ]
    return profiles[branch_index % len(profiles)]


def _branch_contradiction_profile(branch_index: int) -> List[int]:
    profiles = [
        [1, 0, 0, 0, 0],
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0],
        [1, 1, 0, 0, 0],
        [0, 0, 0, 0, 0],
    ]
    return profiles[branch_index % len(profiles)]


def run_parallel_convergence_v10(
    *,
    plan_json: Path,
    output_json: Path,
    history_jsonl: Path,
    compare_json: Path,
    self_heal_policy_json: Path | None = None,
    drift_forecast_json: Path | None = None,
    branch_state_json: Path | None = None,
    branches: int = 3,
) -> Dict[str, Any]:
    plan = _read_json(plan_json)
    policy = _read_json(self_heal_policy_json) if self_heal_policy_json else {}
    drift_forecast = _read_json(drift_forecast_json) if drift_forecast_json else {}
    active_drivers = (
        [str(x) for x in drift_forecast.get("drivers", [])]
        if isinstance(drift_forecast.get("drivers"), list)
        else []
    )
    decision_trace = plan.get("decision_trace", {}) if isinstance(plan.get("decision_trace"), dict) else {}
    prompt = str(plan.get("summary") or decision_trace.get("reason") or "NoStall parallel convergence")

    branch_results: List[Dict[str, Any]] = []
    count = max(2, int(branches))
    branch_state = _read_branch_state(branch_state_json, count) if branch_state_json else _default_branch_state(count)
    for i in range(count):
        traits = _branch_traits(i)
        drifts = iter(_branch_drift_profile(i))
        contradictions = iter(_branch_contradiction_profile(i))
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
            return f"{base_prompt} :: branch-{i+1}-refine-{llm_counter['n']}"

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
        policy_adj = _compute_policy_adjustment(
            traits=traits,
            policy=policy,
            active_drivers=active_drivers,
        )
        evo_adj = _branch_evolution_adjustment(branch_state=branch_state, branch=i + 1, count=count)
        driver_adj = _driver_affinity_adjustment(
            branch_state=branch_state,
            active_drivers=active_drivers,
            branch=i + 1,
            count=count,
        )
        score = max(
            0.0,
            min(
                1.0,
                base_score
                + _to_float(policy_adj.get("net", 0.0), 0.0)
                + _to_float(evo_adj.get("net", 0.0), 0.0)
                + _to_float(driver_adj.get("net", 0.0), 0.0),
            ),
        )
        branch_results.append(
            {
                "branch": i + 1,
                "score": score,
                "score_breakdown": {
                    "base": base_score,
                    "policy_bonus": _to_float(policy_adj.get("bonus", 0.0), 0.0),
                    "policy_penalty": _to_float(policy_adj.get("penalty", 0.0), 0.0),
                    "policy_net": _to_float(policy_adj.get("net", 0.0), 0.0),
                    "evolution_net": _to_float(evo_adj.get("net", 0.0), 0.0),
                    "driver_affinity_net": _to_float(driver_adj.get("net", 0.0), 0.0),
                },
                "traits": traits,
                "policy_reasons": policy_adj.get("reasons", []),
                "driver_affinity_reasons": driver_adj.get("reasons", []),
                "evolution": {
                    "weight": _to_float(evo_adj.get("weight", 0.5), 0.5),
                    "mean_weight": _to_float(evo_adj.get("mean_weight", 0.5), 0.5),
                },
                "converged": bool(conv.get("converged", False)),
                "iterations": int(conv.get("iterations", len(rows)) or len(rows)),
                "kpi": kpi,
                "result": result,
            }
        )

    selected = max(branch_results, key=lambda x: _to_float(x.get("score", 0.0), 0.0))
    selected_result = selected.get("result", {}) if isinstance(selected.get("result"), dict) else {}
    selected_conv = (
        selected_result.get("convergence_result", {})
        if isinstance(selected_result.get("convergence_result"), dict)
        else {}
    )
    selected_trace = selected_conv.get("trace", []) if isinstance(selected_conv.get("trace"), list) else []
    final_output = str(selected_result.get("output", ""))

    trace_payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": "converge_v01_parallel_selected",
        "parallel": {
            "version": "v1.0",
            "branches": count,
            "selected_branch": int(selected.get("branch", 1)),
            "selected_score": _to_float(selected.get("score", 0.0), 0.0),
        },
        "prompt_excerpt": (prompt[:160] + "...") if len(prompt) > 160 else prompt,
        "iterations": selected_trace,
        "converged": bool(selected_conv.get("converged", False)),
        "iterations_count": int(selected_conv.get("iterations", len(selected_trace)) or len(selected_trace)),
        "final_output_excerpt": (final_output[:400] + "...") if len(final_output) > 400 else final_output,
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(trace_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    compare_payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v1.4",
        "policy_context": {
            "policy_version": str(policy.get("version", "")) if isinstance(policy, dict) else "",
            "active_drivers": active_drivers,
            "policy_path": str(self_heal_policy_json) if self_heal_policy_json else "",
            "drift_forecast_path": str(drift_forecast_json) if drift_forecast_json else "",
            "branch_state_path": str(branch_state_json) if branch_state_json else "",
        },
        "branches": [
            {
                "branch": int(x.get("branch", 0)),
                "score": _to_float(x.get("score", 0.0), 0.0),
                "score_breakdown": x.get("score_breakdown", {}),
                "traits": x.get("traits", {}),
                "policy_reasons": x.get("policy_reasons", []),
                "driver_affinity_reasons": x.get("driver_affinity_reasons", []),
                "evolution": x.get("evolution", {}),
                "converged": bool(x.get("converged", False)),
                "iterations": int(x.get("iterations", 0)),
                "kpi": x.get("kpi", {}),
            }
            for x in branch_results
        ],
        "selected_branch": int(selected.get("branch", 1)),
        "selected_score": _to_float(selected.get("score", 0.0), 0.0),
    }
    compare_json.parent.mkdir(parents=True, exist_ok=True)
    compare_json.write_text(json.dumps(compare_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    updated_state = _update_branch_state(
        branch_state=branch_state,
        branch_results=branch_results,
        selected_branch=int(selected.get("branch", 1)),
        count=count,
    )
    updated_state = _update_driver_affinity(
        branch_state=updated_state,
        branch_results=branch_results,
        selected_branch=int(selected.get("branch", 1)),
        active_drivers=active_drivers,
        count=count,
    )
    if branch_state_json:
        _write_branch_state(branch_state_json, updated_state)

    _append_trace_history(history_jsonl=history_jsonl, output_json=output_json, conv=selected_conv)
    return {
        "selected_branch": int(selected.get("branch", 1)),
        "selected_score": _to_float(selected.get("score", 0.0), 0.0),
        "stabilized": bool(selected_result.get("stabilized", False)),
        "loops_used": int(selected_result.get("loops_used", 0) or 0),
        "branch_state_updated": bool(branch_state_json),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Run parallel converge_v01 branches and select best (v1.0).")
    p.add_argument("--plan-json", default=str(DEFAULT_PLAN_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_TRACE_JSON))
    p.add_argument("--history-jsonl", default=str(DEFAULT_TRACE_HISTORY_JSONL))
    p.add_argument("--compare-json", default=str(DEFAULT_COMPARE_JSON))
    p.add_argument("--self-heal-policy-json", default=str(DEFAULT_SELF_HEAL_POLICY_JSON))
    p.add_argument("--drift-forecast-json", default=str(DEFAULT_DRIFT_FORECAST_JSON))
    p.add_argument("--branch-state-json", default=str(DEFAULT_BRANCH_STATE_JSON))
    p.add_argument("--branches", type=int, default=3)
    args = p.parse_args()

    result = run_parallel_convergence_v10(
        plan_json=Path(args.plan_json),
        output_json=Path(args.output_json),
        history_jsonl=Path(args.history_jsonl),
        compare_json=Path(args.compare_json),
        self_heal_policy_json=Path(args.self_heal_policy_json),
        drift_forecast_json=Path(args.drift_forecast_json),
        branch_state_json=Path(args.branch_state_json),
        branches=max(2, int(args.branches)),
    )
    print(f"convergence_trace_json={Path(args.output_json)}")
    print(f"convergence_trace_history_jsonl={Path(args.history_jsonl)}")
    print(f"convergence_parallel_compare_json={Path(args.compare_json)}")
    print(f"convergence_parallel_branch_state_json={Path(args.branch_state_json)}")
    print(f"parallel_selected_branch={int(result.get('selected_branch', 1))}")
    print(f"parallel_selected_score={_to_float(result.get('selected_score', 0.0), 0.0):.6f}")
    print(f"convergence_stabilized={str(bool(result.get('stabilized', False))).lower()}")
    print(f"convergence_loops_used={int(result.get('loops_used', 0) or 0)}")


if __name__ == "__main__":
    main()
