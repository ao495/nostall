from __future__ import annotations

import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

from .evolution_strategy_v04 import select_evolution_strategy_v04
from .loop_correction_v03 import (
    apply_correction_modifiers,
    detect_correction_trigger,
    generate_correction_plan,
    summarize_correction_effect,
)
from .loop_policy_v02 import (
    evaluate_safe_mode_v02,
    extract_loop_trends,
    extract_loop_variance,
    generate_next_plan_v02,
)
from .meta_policy_v01 import (
    apply_meta_policy_to_decisions,
    build_meta_policy_v01,
    extract_meta_signals,
)
from ..knowledge.knowledge_evolution_v01 import (
    apply_knowledge_safety_filter_v01,
    build_knowledge_evolution_v01,
    extract_knowledge_signals_v01,
)
from ..goals.goal_evolution_v01 import (
    apply_goal_safety_filter_v01,
    build_goal_evolution_v01,
    extract_goal_signals_v01,
)
from ..zero_inference.zero_inference_refiner_v01 import refine_zero_inference_v01
from .structural_evolution_v01 import (
    apply_structural_safety_filter_v01,
    build_structural_evolution_v01,
    extract_structural_signals_v01,
)

# --- Drift Forecast 連携 (optional) ---
import sys as _sys
from pathlib import Path as _Path
_DF_PATH = _Path(__file__).parent.parent / "drift_forecast.py"
if _DF_PATH.exists() and str(_DF_PATH.parent) not in _sys.path:
    _sys.path.insert(0, str(_DF_PATH.parent))
try:
    import drift_forecast
except Exception:
    drift_forecast = None

# optional law vector for reasoning bias
_LAW_PATH = _Path(__file__).parent.parent / "artifacts" / "poc_5x3_law.json"
DEFAULT_LAW_SCALE = 0.25


def _load_law_for_reasoning() -> dict:
    try:
        if not _LAW_PATH.exists():
            return {}
        return json.loads(_LAW_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _resolve_drift_perturbation(cycle_id: int) -> tuple[float | None, str | None]:
    init_raw = os.environ.get("NO_STALL_DRIFT_PERTURB_INIT")
    shock_cycle_raw = os.environ.get("NO_STALL_DRIFT_PERTURB_CYCLE")
    shock_value_raw = os.environ.get("NO_STALL_DRIFT_PERTURB_VALUE")

    if shock_cycle_raw is not None and shock_value_raw is not None:
        try:
            if int(shock_cycle_raw) == cycle_id:
                return _safe_float(shock_value_raw, None), "mid_cycle_shock"
        except (TypeError, ValueError):
            pass

    if cycle_id == 1 and init_raw is not None:
        try:
            return _safe_float(init_raw, None), "init_spike"
        except (TypeError, ValueError):
            pass

    return None, None


def _resolve_perturb_dynamics() -> tuple[str, float, float, float]:
    mode = str(os.environ.get("NO_STALL_DRIFT_COUPLING_MODE", "exp")).strip().lower()
    k = _safe_float(os.environ.get("NO_STALL_DRIFT_COUPLING_K", 1.05), 1.05)
    k = max(0.0, k)
    omega = _safe_float(os.environ.get("NO_STALL_DRIFT_COUPLING_OMEGA", 1.0), 1.0)
    omega = max(0.05, omega)

    if mode == "linear":
        # Strong damping branch for conservative response.
        zeta = max(1.2, k)
    else:
        # Experimental branch: k maps directly to damping ratio.
        zeta = k

    return mode, k, omega, max(0.0, zeta)


def _resolve_perturb_limits() -> tuple[float, float]:
    residual_limit = _safe_float(os.environ.get("NO_STALL_DRIFT_RESIDUAL_LIMIT", 1.0), 1.0)
    velocity_limit = _safe_float(os.environ.get("NO_STALL_DRIFT_VELOCITY_LIMIT", 2.0), 2.0)
    residual_limit = max(0.05, residual_limit)
    velocity_limit = max(0.05, velocity_limit)
    return residual_limit, velocity_limit


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _save_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _default_state() -> Dict[str, Any]:
    return {
        "cycle_id": 0,
        "last_explore_result": None,
        "last_reinforce_result": None,
        "last_plan": None,
        "last_status": "init",
        "safe_mode": False,
        "trend": None,
        "variance": None,
        "policy_version": "v0.7",
        "last_correction": None,
        "evolution_strategy": "stabilization",
        "evolution_score": 0.0,
        "evolution_version": "v0.4",
        "last_evolution": None,
        "meta_policy": None,
        "meta_policy_version": "v0.1",
        "structural_evolution": None,
        "structural_evolution_version": "v0.1",
        "knowledge_evolution": None,
        "knowledge_evolution_version": "v0.1",
        "goal_evolution": None,
        "goal_evolution_version": "v0.1",
        "zero_inference": None,
        "zero_inference_version": "v0.1",
        "zero_inference_refine_history": None,
        "zero_inference_refine_summary": None,
        "zero_inference_refine_version": "v0.1",
        "reasoning_tracks": None,
        "reasoning_tracks_version": "v0.1",
        "perturb_residual": 0.0,
        "perturb_velocity": 0.0,
        "perturb_last_cycle": None,
        "perturb_decay": None,
        "perturb_mode": None,
        "perturb_k": None,
        "perturb_omega": None,
        "perturb_zeta": None,
        "perturb_history": [],
    }


def _extract_explore_summary(explore_payload: Dict[str, Any]) -> Dict[str, Any]:
    global_payload = explore_payload.get("global", {}) if isinstance(explore_payload, dict) else {}
    flags = global_payload.get("flags", {}) if isinstance(global_payload, dict) else {}
    details = global_payload.get("fuse_details", {}) if isinstance(global_payload, dict) else {}
    dropped_views = details.get("dropped_views", []) if isinstance(details, dict) else []
    if not isinstance(dropped_views, list):
        dropped_views = []
    views = explore_payload.get("views", [])
    if not isinstance(views, list):
        views = []
    return {
        "global_c_index": _safe_float(global_payload.get("global_c_index", 0.0), 0.0),
        "views_count": len(views),
        "dropped_views_count": len(dropped_views),
        "fallback_used": bool((flags or {}).get("fallback_used", False)),
    }


def _extract_reinforce_summary(reinforce_payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "latest_global_c_index": _safe_float(reinforce_payload.get("latest_global_c_index", 0.0), 0.0),
        "fallback_rate": _safe_float(reinforce_payload.get("fallback_rate", 0.0), 0.0),
        "avg_dropped_views_count": _safe_float(
            reinforce_payload.get("avg_dropped_views_count", 0.0), 0.0
        ),
    }


def _build_conventional_track(explore: Dict[str, Any], reinforce: Dict[str, Any]) -> Dict[str, Any]:
    c_index = _safe_float(explore.get("global_c_index", 0.0), 0.0)
    fallback_rate = _safe_float(reinforce.get("fallback_rate", 0.0), 0.0)
    dropped = _safe_float(explore.get("dropped_views_count", 0.0), 0.0)
    # Day0.5 比較用の簡易 drift 近似。
    drift_proxy = min(1.0, max(0.0, (1.0 - c_index) * 0.6 + fallback_rate * 0.3 + dropped * 0.05))
    coherence_proxy = max(0.0, min(1.0, c_index))
    stability_proxy = max(0.0, min(1.0, 1.0 - drift_proxy))
    return {
        "track": "conventional",
        "drift": drift_proxy,
        "coherence": coherence_proxy,
        "stability": stability_proxy,
    }


def _build_zero_track(zero_inference: Dict[str, Any]) -> Dict[str, Any]:
    sensors = zero_inference.get("sensors", {}) if isinstance(zero_inference, dict) else {}
    return {
        "track": "zero_inference",
        "drift": _safe_float(sensors.get("drift", 1.0), 1.0),
        "coherence": _safe_float(sensors.get("coherence", 0.0), 0.0),
        "stability": _safe_float(sensors.get("stability", 0.0), 0.0),
    }


def _select_reasoning_track(conventional: Dict[str, Any], zero_track: Dict[str, Any]) -> Dict[str, Any]:
    conv_drift = _safe_float(conventional.get("drift", 1.0), 1.0)
    zero_drift = _safe_float(zero_track.get("drift", 1.0), 1.0)
    if zero_drift <= conv_drift:
        adopted = "zero_inference"
    else:
        adopted = "conventional"
    return {
        "adopted": adopted,
        "drift_gap": round(conv_drift - zero_drift, 6),
        "conventional": conventional,
        "zero_inference": zero_track,
    }


def _load_jsonl(path: Path) -> list[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            rows.append(payload)
    return rows


def _append_history(history_path: Path, row: Dict[str, Any]) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False) + "\n")


def _build_result(
    state_path: Path,
    history_path: Path,
    cycle_id: int,
    status: str,
    safe_mode: bool,
    plan: Dict[str, Any],
    row: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "status": status,
        "cycle_id": cycle_id,
        "safe_mode": safe_mode,
        "plan": plan,
        "state_json": str(state_path),
        "history_jsonl": str(history_path),
        "row": row,
    }


def run_civilization_loop_v01(
    state_path: str = "no_stall/loop/loop_state_v01.json",
    history_path: str = "no_stall/loop/loop_history_v01.jsonl",
    explore_json: str = "no_stall/minis/parallel_cycle_report_v02.json",
    reinforce_json: str = "no_stall/dashboard/parallel_mini_reinforcement_dashboard_v02.json",
    output_json: str = "",
    return_dict: bool = False,
) -> Dict[str, Any] | None:
    state_file = Path(state_path)
    history_file = Path(history_path)
    explore_file = Path(explore_json)
    reinforce_file = Path(reinforce_json)

    state = _load_json(state_file) or _default_state()
    cycle_id = _safe_int(state.get("cycle_id", 0), 0) + 1

    explore_payload = _load_json(explore_file)
    reinforce_payload = _load_json(reinforce_file)
    inputs_ready = bool(explore_payload) and bool(reinforce_payload)

    zero_input_payload = {
        "type": "structured",
        "raw": json.dumps(
            {"explore": explore_payload, "reinforce": reinforce_payload},
            ensure_ascii=False,
            sort_keys=True,
        ),
        "hints": ["civilization_loop", "day0.5", "zero_inference"],
    }
    zero_refined = refine_zero_inference_v01(zero_input_payload, max_loops=3, drift_eps=0.02)
    zero_inference = zero_refined.get("final", {}) if isinstance(zero_refined, dict) else {}
    if not isinstance(zero_inference, dict):
        zero_inference = {}
    zero_refine_history = (
        list(zero_refined.get("history", []))
        if isinstance(zero_refined, dict) and isinstance(zero_refined.get("history"), list)
        else []
    )
    zero_refine_summary = (
        dict(zero_refined.get("summary", {}))
        if isinstance(zero_refined, dict) and isinstance(zero_refined.get("summary"), dict)
        else {}
    )
    # Residual perturbation dynamics (2nd-order spring-damper):
    # x(residual) and v(velocity) are persisted so shock response is truly temporal.
    residual_limit, velocity_limit = _resolve_perturb_limits()
    prev_residual = _safe_float(state.get("perturb_residual", 0.0), 0.0)
    prev_velocity = _safe_float(state.get("perturb_velocity", 0.0), 0.0)
    residual = prev_residual
    velocity = prev_velocity
    perturb_value, perturb_kind = _resolve_drift_perturbation(cycle_id)
    shock_applied = False
    if perturb_value is not None:
        residual = _clamp(_safe_float(perturb_value, 0.0), -residual_limit, residual_limit)
        velocity = 0.0
        shock_applied = True

    sensors = zero_inference.get("sensors", {}) if isinstance(zero_inference.get("sensors"), dict) else {}
    if not isinstance(sensors, dict):
        sensors = {}
    base_drift = _clamp01(_safe_float(sensors.get("drift", 1.0), 1.0))
    drift_with_residual = _clamp01(base_drift + residual)
    sensors["drift"] = drift_with_residual
    sensors["stability"] = _clamp01(1.0 - drift_with_residual)
    zero_inference["sensors"] = sensors

    initial = _safe_float(zero_refine_summary.get("initial_drift", base_drift), base_drift)
    initial = max(initial, drift_with_residual)
    final = drift_with_residual
    zero_refine_summary["initial_drift"] = round(initial, 6)
    zero_refine_summary["final_drift"] = round(final, 6)
    zero_refine_summary["drift_delta"] = round(initial - final, 6)
    zero_refine_summary["drift_ratio"] = round(final / initial, 6) if initial > 0 else None
    zero_refine_summary["perturbation"] = {
        "kind": perturb_kind if shock_applied else "residual_carry",
        "cycle": cycle_id,
        "value": round(residual, 6),
        "velocity": round(velocity, 6),
        "base_drift": round(base_drift, 6),
        "drift_after_perturb": round(final, 6),
    }

    explore_summary = _extract_explore_summary(explore_payload)
    reinforce_summary = _extract_reinforce_summary(reinforce_payload)
    conventional_track = _build_conventional_track(explore_summary, reinforce_summary)
    zero_track = _build_zero_track(zero_inference)
    reasoning_tracks = _select_reasoning_track(conventional_track, zero_track)
    prior_rows = _load_jsonl(history_file)
    policy_rows = list(prior_rows)
    # Include current observation so planning reflects current cycle state.
    policy_rows.append(
        {
            "explore": explore_summary,
            "reinforce": reinforce_summary,
        }
    )
    trends = extract_loop_trends(policy_rows, max_rows=5)
    variance = extract_loop_variance(policy_rows, max_rows=5)
    meta_signals = extract_meta_signals(policy_rows, lookback=10)
    meta_policy = build_meta_policy_v01(meta_signals)
    plan, plan_score = generate_next_plan_v02(reinforce_summary, trends, variance)
    safe_mode = evaluate_safe_mode_v02(reinforce_summary, trends, variance)
    correction_triggered, trigger_reasons = detect_correction_trigger(policy_rows, trends, variance)
    correction = {
        "triggered": correction_triggered,
        "trigger_reason": trigger_reasons,
        "actions": [],
        "modifiers": {},
        "effect": summarize_correction_effect(reinforce_summary, reinforce_summary),
    }
    evolution = select_evolution_strategy_v04(policy_rows, trends, variance, reinforce_summary)
    status = "success"

    if not inputs_ready:
        safe_mode = True
        status = "failed"
        plan = {"mode": "halt", "reason": "missing_inputs"}
    elif safe_mode:
        status = "safe_mode"
        plan = {"mode": "halt", "reason": "safe_mode_triggered"}
    elif correction_triggered:
        plan = generate_correction_plan(trigger_reasons)
        correction["actions"] = list(plan.get("actions", [])) if isinstance(plan.get("actions"), list) else []
        correction["modifiers"] = apply_correction_modifiers(trigger_reasons)

    evolution_modifiers = dict(evolution.get("modifiers", {})) if isinstance(evolution.get("modifiers"), dict) else {}
    if correction_triggered:
        # Correction path gets priority and enriches exploration modifiers.
        correction_modifiers = correction.get("modifiers", {})
        if isinstance(correction_modifiers, dict):
            evolution_modifiers.update(correction_modifiers)
    adjusted = apply_meta_policy_to_decisions(plan, correction, evolution, meta_policy)
    plan = adjusted["plan"]
    correction = adjusted["correction"]
    evolution = adjusted["evolution"]

    structural_signals = extract_structural_signals_v01(
        history_rows=policy_rows,
        explore_summary=explore_summary,
        reinforce_summary=reinforce_summary,
        trends=trends,
        variance=variance,
        meta_policy=meta_policy,
        lookback=8,
    )
    structural = build_structural_evolution_v01(structural_signals)
    structural = apply_structural_safety_filter_v01(
        structural=structural,
        safe_mode=safe_mode,
        fallback_used=bool(explore_summary.get("fallback_used", False)),
    )
    structural["signals"] = structural_signals
    structural["structural_version"] = "v0.1"

    structural_modifiers = structural.get("modifiers", {})
    if isinstance(structural_modifiers, dict):
        evolution_modifiers.update(structural_modifiers)

    knowledge_signals = extract_knowledge_signals_v01(
        history_rows=policy_rows,
        reinforce_summary=reinforce_summary,
        trends=trends,
        variance=variance,
        structural=structural,
        meta_policy=meta_policy,
        lookback=10,
    )
    knowledge = build_knowledge_evolution_v01(knowledge_signals)
    knowledge = apply_knowledge_safety_filter_v01(
        knowledge=knowledge,
        safe_mode=safe_mode,
        correction_triggered=bool(correction.get("triggered", False)),
    )
    knowledge["signals"] = knowledge_signals
    knowledge["knowledge_version"] = "v0.1"

    knowledge_modifiers = knowledge.get("modifiers", {})
    if isinstance(knowledge_modifiers, dict):
        evolution_modifiers.update(knowledge_modifiers)

    goal_signals = extract_goal_signals_v01(
        history_rows=policy_rows,
        reinforce_summary=reinforce_summary,
        meta_policy=meta_policy,
        structural=structural,
        knowledge=knowledge,
        evolution=evolution,
        lookback=12,
    )
    # --- Scheduler の最新 decision から drift_forecast を注入 ---
    try:
        sched_path = Path("no_stall/scheduler/evolution_control_decision.json")
        if sched_path.exists():
            sd = _load_json(sched_path)
            s_signals = sd.get("signals", {}) if isinstance(sd.get("signals"), dict) else {}
            if s_signals:
                # drift_forecast は dict で期待される
                goal_signals["drift_forecast"] = s_signals.get("drift_forecast", s_signals.get("drift_forecast", {}))
                # inject law vector if available to bias goal evolution signals
                try:
                    law = _load_law_for_reasoning()
                    if isinstance(law, dict) and law:
                        # expose minimal summary
                        goal_signals["law_vector"] = law.get("law_vector")
                        proj = float(law.get("proj_scalar", 0.0))
                        # normalized proj scalar exposure and scaled effect
                        goal_signals["law_proj_scalar"] = proj
                        goal_signals["law_effect"] = float(proj * DEFAULT_LAW_SCALE)
                except Exception:
                    pass
    except Exception:
        # 非致命：単に注入しない
        pass
    goal_evolution = build_goal_evolution_v01(goal_signals)
    goal_evolution = apply_goal_safety_filter_v01(
        goal=goal_evolution,
        safe_mode=safe_mode,
        correction_triggered=bool(correction.get("triggered", False)),
    )
    zero_sensors = zero_inference.get("sensors", {}) if isinstance(zero_inference.get("sensors"), dict) else {}
    goal_evolution["zero_drift"] = _safe_float(zero_sensors.get("drift", 1.0), 1.0)
    goal_evolution["zero_coherence"] = _safe_float(zero_sensors.get("coherence", 0.0), 0.0)
    goal_evolution["zero_stability"] = _safe_float(zero_sensors.get("stability", 0.0), 0.0)
    goal_evolution["signals"] = goal_signals
    goal_evolution["goal_version"] = "v0.1"

    goal_mode = str(goal_evolution.get("mode", "stabilize_goal"))
    goal_modifiers: Dict[str, Any] = {
        "goal_mode": goal_mode,
        "goal_expand": goal_mode == "expand_goal",
        "goal_stabilize": goal_mode == "stabilize_goal",
        "goal_refine": goal_mode == "refine_goal",
        "goal_reconstruct": goal_mode == "reconstruct_goal",
        "goal_hold": goal_mode == "hold_goal",
    }
    evolution_modifiers.update(goal_modifiers)

    row = {
        "timestamp": _now_iso(),
        "cycle_id": cycle_id,
        "explore": explore_summary,
        "reinforce": reinforce_summary,
        "trend": trends,
        "variance": variance,
        "plan_score": plan_score,
        "plan": plan,
        "correction": correction,
        "evolution": evolution,
        "exploration_modifiers": evolution_modifiers,
        "meta_policy": meta_policy,
        "meta_policy_version": "v0.1",
        "structural_evolution": structural,
        "structural_evolution_version": "v0.1",
        "knowledge_evolution": knowledge,
        "knowledge_evolution_version": "v0.1",
        "goal_evolution": goal_evolution,
        "goal_evolution_version": "v0.1",
        "zero_inference": zero_inference,
        "zero_inference_version": "v0.1",
        "zero_inference_refine_history": zero_refine_history,
        "zero_inference_refine_summary": zero_refine_summary,
        "zero_inference_refine_version": "v0.1",
        "reasoning_tracks": reasoning_tracks,
        "reasoning_tracks_version": "v0.1",
        "perturbation_state": {
            "prev_residual": round(prev_residual, 6),
            "prev_velocity": round(prev_velocity, 6),
            "applied_residual": round(residual, 6),
            "applied_velocity": round(velocity, 6),
            "shock_applied": shock_applied,
        },
        "status": status,
        "safe_mode": safe_mode,
        "policy_version": "v0.7",
    }
    # Compact forecast summary for easy analytics (one-line per cycle)
    try:
        df = goal_signals.get("drift_forecast") if isinstance(goal_signals.get("drift_forecast"), dict) else goal_signals.get("drift_forecast", {})
        row["forecast_summary"] = {
            "drift": df.get("forecast_drift") if isinstance(df, dict) else None,
            "heal_factor": df.get("recommended_heal_factor") if isinstance(df, dict) else None,
            "mode": df.get("recommended_mode") if isinstance(df, dict) else None,
            "bias": df.get("bias_correction") if isinstance(df, dict) else None,
            "confidence": df.get("forecast_confidence") if isinstance(df, dict) else None,
            "law_bias": df.get("law_bias") if isinstance(df, dict) else goal_signals.get("law_proj_scalar"),
        }
    except Exception:
        pass
    _append_history(history_file, row)

    perturb_mode, perturb_k, perturb_omega, perturb_zeta = _resolve_perturb_dynamics()
    # Semi-implicit Euler integration (dt=1 cycle).
    accel = -((perturb_omega ** 2) * residual) - (2.0 * perturb_zeta * perturb_omega * velocity)
    next_velocity = _clamp(velocity + accel, -velocity_limit, velocity_limit)
    next_residual = _clamp(residual + next_velocity, -residual_limit, residual_limit)
    perturb_decay = _clamp01(math.exp(-perturb_zeta))

    perturb_history = list(state.get("perturb_history", [])) if isinstance(state.get("perturb_history"), list) else []
    perturb_history.append(
        {
            "cycle": cycle_id,
            "prev_residual": round(prev_residual, 6),
            "prev_velocity": round(prev_velocity, 6),
            "applied_residual": round(residual, 6),
            "applied_velocity": round(velocity, 6),
            "acceleration": round(accel, 6),
            "next_residual": round(next_residual, 6),
            "next_velocity": round(next_velocity, 6),
            "decay": round(perturb_decay, 6),
            "mode": perturb_mode,
            "k": round(perturb_k, 6),
            "omega": round(perturb_omega, 6),
            "zeta": round(perturb_zeta, 6),
            "residual_limit": round(residual_limit, 6),
            "velocity_limit": round(velocity_limit, 6),
            "shock_applied": shock_applied,
        }
    )
    if len(perturb_history) > 100:
        perturb_history = perturb_history[-100:]

    new_state = {
        "cycle_id": cycle_id,
        "last_explore_result": explore_summary,
        "last_reinforce_result": reinforce_summary,
        "last_plan": plan,
        "last_status": status,
        "safe_mode": safe_mode,
        "trend": trends,
        "variance": variance,
        "policy_version": "v0.7",
        "last_correction": correction,
        "evolution_strategy": str(evolution.get("mode", "stabilization")),
        "evolution_score": _safe_float(evolution.get("strategy_score", 0.0), 0.0),
        "evolution_version": str(evolution.get("evolution_version", "v0.4")),
        "last_evolution": evolution,
        "meta_policy": meta_policy,
        "meta_policy_version": "v0.1",
        "structural_evolution": structural,
        "structural_evolution_version": "v0.1",
        "knowledge_evolution": knowledge,
        "knowledge_evolution_version": "v0.1",
        "goal_evolution": goal_evolution,
        "goal_evolution_version": "v0.1",
        "zero_inference": zero_inference,
        "zero_inference_version": "v0.1",
        "zero_inference_refine_history": zero_refine_history,
        "zero_inference_refine_summary": zero_refine_summary,
        "zero_inference_refine_version": "v0.1",
        "reasoning_tracks": reasoning_tracks,
        "reasoning_tracks_version": "v0.1",
        "perturb_residual": round(next_residual, 6),
        "perturb_velocity": round(next_velocity, 6),
        "perturb_last_cycle": cycle_id,
        "perturb_decay": round(perturb_decay, 6),
        "perturb_mode": perturb_mode,
        "perturb_k": round(perturb_k, 6),
        "perturb_omega": round(perturb_omega, 6),
        "perturb_zeta": round(perturb_zeta, 6),
        "perturb_residual_limit": round(residual_limit, 6),
        "perturb_velocity_limit": round(velocity_limit, 6),
        "perturb_history": perturb_history,
    }
    # --- Send feedback to drift_forecast (if available) ---
    try:
        if drift_forecast is not None and hasattr(drift_forecast, "ingest_feedback"):
            sched_path = Path("no_stall/scheduler/evolution_control_decision.json")
            dec = {}
            try:
                if sched_path.exists():
                    dec = _load_json(sched_path)
            except Exception:
                dec = {}
            s_signals = dec.get("signals", {}) if isinstance(dec.get("signals"), dict) else {}
            df = s_signals.get("drift_forecast") if isinstance(s_signals.get("drift_forecast"), dict) else s_signals.get("drift_forecast", {})
            applied_actions = {
                "applied_schedule_changes": s_signals.get("applied_schedule_changes"),
                "applied_heal_actions": s_signals.get("applied_heal_actions"),
            }
            feedback = {
                "timestamp": _now_iso(),
                "forecast_drift": df.get("forecast_drift") if isinstance(df, dict) else df,
                "forecast_confidence": df.get("forecast_confidence") if isinstance(df, dict) else None,
                "recommended_heal_factor": df.get("recommended_heal_factor") if isinstance(df, dict) else None,
                "drift_final": zero_refine_summary.get("final_drift") if isinstance(zero_refine_summary, dict) else None,
                "applied_actions": applied_actions,
            }
            try:
                drift_forecast.ingest_feedback(feedback)
            except Exception:
                pass
    except Exception:
        pass

    _save_json(state_file, new_state)

    result = _build_result(
        state_path=state_file,
        history_path=history_file,
        cycle_id=cycle_id,
        status=status,
        safe_mode=safe_mode,
        plan=plan,
        row=row,
    )
    if output_json:
        _save_json(Path(output_json), result)

    if return_dict:
        return result
    return None


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run civilization loop Day1->Day8 integrated")
    parser.add_argument("--state-json", default="no_stall/loop/loop_state_v01.json")
    parser.add_argument("--history-jsonl", default="no_stall/loop/loop_history_v01.jsonl")
    parser.add_argument("--explore-json", default="no_stall/minis/parallel_cycle_report_v02.json")
    parser.add_argument(
        "--reinforce-json", default="no_stall/dashboard/parallel_mini_reinforcement_dashboard_v02.json"
    )
    parser.add_argument("--output-json", default="")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    result = run_civilization_loop_v01(
        state_path=args.state_json,
        history_path=args.history_jsonl,
        explore_json=args.explore_json,
        reinforce_json=args.reinforce_json,
        output_json=args.output_json,
        return_dict=True,
    )
    assert isinstance(result, dict)
    print(f"civilization_loop_status={result.get('status')}")
    print(f"civilization_loop_cycle_id={result.get('cycle_id')}")
    print(f"civilization_loop_safe_mode={str(result.get('safe_mode')).lower()}")
    plan = result.get("plan", {}) if isinstance(result.get("plan"), dict) else {}
    print(f"civilization_loop_plan_mode={plan.get('mode', 'unknown')}")
    row = result.get("row", {}) if isinstance(result.get("row"), dict) else {}
    correction = row.get("correction", {}) if isinstance(row.get("correction"), dict) else {}
    print(f"civilization_loop_correction_triggered={str(correction.get('triggered', False)).lower()}")
    evolution = row.get("evolution", {}) if isinstance(row.get("evolution"), dict) else {}
    print(f"civilization_loop_evolution_strategy={evolution.get('mode', 'unknown')}")
    structural = row.get("structural_evolution", {})
    if not isinstance(structural, dict):
        structural = {}
    print(f"civilization_loop_structural_mode={structural.get('mode', 'unknown')}")
    print(f"civilization_loop_structural_fitness={_safe_float(structural.get('fitness_score', 0.0), 0.0):.4f}")
    knowledge = row.get("knowledge_evolution", {})
    if not isinstance(knowledge, dict):
        knowledge = {}
    print(f"civilization_loop_knowledge_mode={knowledge.get('mode', 'unknown')}")
    print(f"civilization_loop_knowledge_fitness={_safe_float(knowledge.get('fitness_score', 0.0), 0.0):.4f}")
    goal = row.get("goal_evolution", {})
    if not isinstance(goal, dict):
        goal = {}
    print(f"civilization_loop_goal_mode={goal.get('mode', 'unknown')}")
    print(f"civilization_loop_goal_fitness={_safe_float(goal.get('fitness_score', 0.0), 0.0):.4f}")
    zero = row.get("zero_inference", {})
    if not isinstance(zero, dict):
        zero = {}
    sensors = zero.get("sensors", {}) if isinstance(zero.get("sensors"), dict) else {}
    trace = zero.get("fusion", {}).get("trace", {}) if isinstance(zero.get("fusion"), dict) else {}
    print(f"civilization_loop_zero_best_mini={trace.get('best_mini', 'unknown')}")
    print(f"civilization_loop_zero_drift={_safe_float(sensors.get('drift', 1.0), 1.0):.4f}")
    refine_summary = row.get("zero_inference_refine_summary", {})
    if not isinstance(refine_summary, dict):
        refine_summary = {}
    print(f"civilization_loop_zero_refine_iterations={_safe_int(refine_summary.get('iterations', 0), 0)}")
    print(f"civilization_loop_zero_refine_drift_delta={_safe_float(refine_summary.get('drift_delta', 0.0), 0.0):.4f}")
    tracks = row.get("reasoning_tracks", {}) if isinstance(row.get("reasoning_tracks"), dict) else {}
    print(f"civilization_loop_reasoning_adopted={tracks.get('adopted', 'unknown')}")
    print(f"civilization_loop_reasoning_drift_gap={_safe_float(tracks.get('drift_gap', 0.0), 0.0):.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
