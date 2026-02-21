from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_STATUS_PATH = Path("no_stall/scheduler/scheduler_status.json")
DEFAULT_HEAL_PATH = Path("no_stall/scheduler/scheduler_heal_result.json")
DEFAULT_PLAN_PATH = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_APPLY_PATH = Path("no_stall/scheduler/scheduler_apply_result.json")
DEFAULT_MINI_FEEDBACK_PATH = Path("no_stall/scheduler/mini_feedback_report.json")
DEFAULT_MINI_TRACE_HEALTH_PATH = Path("no_stall/scheduler/mini_trace_health.json")
DEFAULT_EVOLUTION_CONTROL_PATH = Path("no_stall/scheduler/evolution_control_decision.json")
DEFAULT_CAUSAL_EVOLUTION_LOG_PATH = Path("no_stall/scheduler/causal_evolution_log.jsonl")
DEFAULT_CIVILIZATION_LOOP_RESULT_PATH = Path("no_stall/loop/loop_result_v01.json")
DEFAULT_HISTORY_PATH = Path("no_stall/scheduler/scheduler_history.jsonl")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    except OSError:
        return []
    return rows


def _parse_iso_datetime(text: Any) -> datetime | None:
    s = str(text or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def _causal_evolution_7d_aggregate(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    valid = [r for r in rows if isinstance(r, dict)]
    if not valid:
        return {
            "bias_7d": 0.0,
            "speed_7d": 1.0,
            "vector_score_stability_7d": 0.0,
            "vector_delta_drift_7d": 0.0,
            "vector_stability_rate_7d": 0.0,
        }
    ts_vals = [_parse_iso_datetime(r.get("timestamp")) for r in valid]
    ts_vals = [t for t in ts_vals if t is not None]
    ref = max(ts_vals) if ts_vals else datetime.now(timezone.utc)
    threshold = ref - timedelta(days=7)
    recent = []
    for r in valid:
        ts = _parse_iso_datetime(r.get("timestamp"))
        if ts is None or ts < threshold:
            continue
        recent.append(r)
    if not recent:
        recent = valid[-7:]

    def _avg(vals: List[float], default: float = 0.0) -> float:
        return (sum(vals) / len(vals)) if vals else default

    bias = [_safe_float(r.get("causal_evolution_bias", 0.0), 0.0) for r in recent]
    speed = [_safe_float(r.get("causal_speed_factor", 1.0), 1.0) for r in recent]
    v_ss: List[float] = []
    v_dd: List[float] = []
    v_sr: List[float] = []
    for r in recent:
        vec = r.get("causal_vector", {}) if isinstance(r.get("causal_vector"), dict) else {}
        v_ss.append(_safe_float(vec.get("score_stability", 0.0), 0.0))
        v_dd.append(_safe_float(vec.get("delta_drift", 0.0), 0.0))
        v_sr.append(_safe_float(vec.get("stability_rate", 0.0), 0.0))

    return {
        "bias_7d": _avg(bias, 0.0),
        "speed_7d": _avg(speed, 1.0),
        "vector_score_stability_7d": _avg(v_ss, 0.0),
        "vector_delta_drift_7d": _avg(v_dd, 0.0),
        "vector_stability_rate_7d": _avg(v_sr, 0.0),
    }


def _flip_negative_count_7d(
    rows: List[Dict[str, Any]],
    *,
    date_iso: str,
    current_flip: str,
) -> Dict[str, float]:
    try:
        current_date = datetime.fromisoformat(str(date_iso)).date()
    except ValueError:
        current_date = datetime.now(timezone.utc).date()
    start = current_date - timedelta(days=6)
    count = 0
    total = 0
    for r in rows:
        if not isinstance(r, dict):
            continue
        d_txt = str(r.get("date", ""))
        try:
            d = datetime.fromisoformat(d_txt).date()
        except ValueError:
            continue
        if d < start or d > current_date:
            continue
        total += 1
        flip = str(r.get("evolution_causal_bias_flip", "none"))
        if flip == "positive_to_negative":
            count += 1

    # 現在日のスナップショットは rows に未反映なので手動で加算。
    total += 1
    if str(current_flip) == "positive_to_negative":
        count += 1
    ratio = (float(count) / float(total)) if total > 0 else 0.0
    return {"count_7d": float(count), "ratio_7d": ratio}


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, ensure_ascii=False) for r in rows]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def build_scheduler_history(
    *,
    status_json: Path | None = None,
    heal_json: Path | None = None,
    plan_json: Path | None = None,
    apply_json: Path | None = None,
    mini_feedback_json: Path | None = None,
    mini_trace_health_json: Path | None = None,
    evolution_control_json: Path | None = None,
    causal_evolution_log_jsonl: Path | None = None,
    civilization_loop_result_json: Path | None = None,
    history_jsonl: Path | None = None,
    keep_days: int = 14,
    snapshot_date: str | None = None,
) -> Path:
    status = _read_json(status_json or DEFAULT_STATUS_PATH)
    heal = _read_json(heal_json or DEFAULT_HEAL_PATH)
    plan = _read_json(plan_json or DEFAULT_PLAN_PATH)
    apply_result = _read_json(apply_json or DEFAULT_APPLY_PATH)
    mini_feedback = _read_json(mini_feedback_json or DEFAULT_MINI_FEEDBACK_PATH)
    mini_trace_health = _read_json(mini_trace_health_json or DEFAULT_MINI_TRACE_HEALTH_PATH)
    evolution_control = _read_json(evolution_control_json or DEFAULT_EVOLUTION_CONTROL_PATH)
    loop_result = _read_json(civilization_loop_result_json or DEFAULT_CIVILIZATION_LOOP_RESULT_PATH)
    causal_evolution_rows = _read_jsonl(causal_evolution_log_jsonl or DEFAULT_CAUSAL_EVOLUTION_LOG_PATH)
    causal_evolution_7d = _causal_evolution_7d_aggregate(causal_evolution_rows)
    history_path = history_jsonl or DEFAULT_HISTORY_PATH
    evolution_targets = (
        evolution_control.get("targets", {}) if isinstance(evolution_control.get("targets"), dict) else {}
    )
    evolution_signals = (
        evolution_control.get("signals", {}) if isinstance(evolution_control.get("signals"), dict) else {}
    )
    evolution_trend = evolution_control.get("trend", {}) if isinstance(evolution_control.get("trend"), dict) else {}
    evolution_risk_flags = (
        evolution_control.get("risk_flags", []) if isinstance(evolution_control.get("risk_flags"), list) else []
    )

    proposed = plan.get("proposed_changes", [])
    if not isinstance(proposed, list):
        proposed = []
    shifts = [_safe_float(x.get("shift_minutes", 0.0), 0.0) for x in proposed if isinstance(x, dict)]
    avg_shift = (sum(shifts) / len(shifts)) if shifts else 0.0
    decision_trace = plan.get("decision_trace", {}) if isinstance(plan.get("decision_trace"), dict) else {}
    causal_estimator = (
        decision_trace.get("causal_credit_estimator", {})
        if isinstance(decision_trace.get("causal_credit_estimator"), dict)
        else {}
    )
    weighted_score = _safe_float(decision_trace.get("weighted_score", 0.0), 0.0)
    final_shift = _safe_int(decision_trace.get("final_shift_minutes", 0), 0)
    reason = str(decision_trace.get("reason", ""))
    components = decision_trace.get("components", {}) if isinstance(decision_trace.get("components"), dict) else {}
    weights = decision_trace.get("weights", {}) if isinstance(decision_trace.get("weights"), dict) else {}
    weight_update = (
        decision_trace.get("weight_update", {}) if isinstance(decision_trace.get("weight_update"), dict) else {}
    )
    old_weights = weight_update.get("old", {}) if isinstance(weight_update.get("old"), dict) else {}
    new_weights = weight_update.get("new", {}) if isinstance(weight_update.get("new"), dict) else {}
    weight_delta: Dict[str, float] = {}
    keys = set(old_weights.keys()) | set(new_weights.keys())
    for k in keys:
        old_v = _safe_float(old_weights.get(k, 0.0), 0.0)
        new_v = _safe_float(new_weights.get(k, old_v), old_v)
        weight_delta[k] = round(new_v - old_v, 6)
    drift_sensor = _safe_float(
        decision_trace.get("drift_sensor_score", components.get("drift_variance", 0.0)),
        0.0,
    )
    variance_sensor = _safe_float(
        decision_trace.get("variance_sensor_score", components.get("variance", 0.0)),
        0.0,
    )
    contradiction_sensor = _safe_float(
        decision_trace.get("contradiction_sensor_score", components.get("contradiction", 0.0)),
        0.0,
    )
    zero_drift = _safe_float(decision_trace.get("zero_drift", -1.0), -1.0)
    zero_coherence = _safe_float(decision_trace.get("zero_coherence", -1.0), -1.0)
    zero_stability = _safe_float(decision_trace.get("zero_stability", -1.0), -1.0)
    refine_iterations = _safe_int(decision_trace.get("refine_iterations", 0), 0)
    drift_initial = _safe_float(decision_trace.get("drift_initial", -1.0), -1.0)
    drift_final = _safe_float(decision_trace.get("drift_final", -1.0), -1.0)
    drift_delta = _safe_float(decision_trace.get("drift_delta", 0.0), 0.0)
    drift_ratio = _safe_float(decision_trace.get("drift_ratio", -1.0), -1.0)
    if zero_drift < 0.0 or zero_coherence < 0.0 or zero_stability < 0.0:
        loop_row = loop_result.get("row", {}) if isinstance(loop_result.get("row"), dict) else {}
        loop_zero = loop_row.get("zero_inference", {}) if isinstance(loop_row.get("zero_inference"), dict) else {}
        loop_sensors = loop_zero.get("sensors", {}) if isinstance(loop_zero.get("sensors"), dict) else {}
        loop_refine = (
            loop_row.get("zero_inference_refine_summary", {})
            if isinstance(loop_row.get("zero_inference_refine_summary"), dict)
            else {}
        )
        if zero_drift < 0.0:
            zero_drift = _safe_float(loop_sensors.get("drift", -1.0), -1.0)
        if zero_coherence < 0.0:
            zero_coherence = _safe_float(loop_sensors.get("coherence", -1.0), -1.0)
        if zero_stability < 0.0:
            zero_stability = _safe_float(loop_sensors.get("stability", -1.0), -1.0)
        if refine_iterations <= 0:
            refine_iterations = _safe_int(loop_refine.get("iterations", 0), 0)
        if drift_initial < 0.0:
            drift_initial = _safe_float(loop_refine.get("initial_drift", -1.0), -1.0)
        if drift_final < 0.0:
            drift_final = _safe_float(loop_refine.get("final_drift", -1.0), -1.0)
        if abs(drift_delta) < 1e-12:
            drift_delta = _safe_float(loop_refine.get("drift_delta", 0.0), 0.0)
        if drift_ratio < 0.0:
            drift_ratio = _safe_float(loop_refine.get("drift_ratio", -1.0), -1.0)
            if drift_ratio < 0.0 and drift_initial > 0.0 and drift_final >= 0.0:
                drift_ratio = drift_final / drift_initial
    mh_errors = mini_trace_health.get("errors", []) if isinstance(mini_trace_health.get("errors"), list) else []
    mh_warnings = mini_trace_health.get("warnings", []) if isinstance(mini_trace_health.get("warnings"), list) else []
    mh_ok = bool(mini_trace_health.get("ok", False))
    if len(mh_errors) > 0:
        mh_class = "red"
    elif len(mh_warnings) > 0:
        mh_class = "yellow"
    elif mh_ok:
        mh_class = "green"
    else:
        mh_class = "yellow"

    date = snapshot_date or datetime.now(timezone.utc).date().isoformat()
    existing_rows = _read_jsonl(history_path)
    existing_rows = [r for r in existing_rows if str(r.get("date", "")) != date]
    flip7 = _flip_negative_count_7d(
        existing_rows,
        date_iso=date,
        current_flip=str(evolution_signals.get("causal_bias_flip", "none")),
    )

    snapshot = {
        "date": date,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "failure_count": _safe_int((status.get("summary") or {}).get("failed", 0), 0),
        "heal_count": _safe_int((heal.get("summary") or {}).get("retried", 0), 0),
        "heal_success": _safe_int((heal.get("summary") or {}).get("retry_success", 0), 0),
        "avg_plan_shift_minutes": round(avg_shift, 3),
        "auto_apply_count": _safe_int((apply_result.get("summary") or {}).get("applied_count", 0), 0),
        "auto_apply_decision": str(apply_result.get("decision", "")),
        "decision_trace_weighted_score": round(weighted_score, 6),
        "decision_trace_final_shift_minutes": final_shift,
        "reasoning_mode": str(decision_trace.get("reasoning_mode_selected", "stable")),
        "zero_drift_auto": bool(decision_trace.get("zero_drift_auto", False)),
        "zero_drift_reason": str(decision_trace.get("zero_drift_reason", "")),
        "safe_to_safe_ratio_30d": round(
            _safe_float(decision_trace.get("safe_to_safe_ratio_30d", 0.0), 0.0), 6
        ),
        "decision_trace_reason": reason,
        "decision_trace_weights": {k: round(_safe_float(v, 0.0), 6) for k, v in weights.items()},
        "decision_trace_weight_update": weight_update,
        "decision_trace_weight_delta": weight_delta,
        "decision_trace_alpha_old": round(_safe_float(weight_update.get("alpha_old", 0.0), 0.0), 6),
        "decision_trace_alpha_new": round(_safe_float(weight_update.get("alpha_new", 0.0), 0.0), 6),
        "decision_trace_alpha_reason": str(weight_update.get("alpha_reason", "")),
        "decision_trace_components": {k: round(_safe_float(v, 0.0), 6) for k, v in components.items()},
        "decision_trace_drift_sensor": round(drift_sensor, 6),
        "decision_trace_variance_sensor": round(variance_sensor, 6),
        "decision_trace_contradiction_sensor": round(contradiction_sensor, 6),
        "zero_drift": round(zero_drift, 6) if zero_drift >= 0.0 else None,
        "zero_coherence": round(zero_coherence, 6) if zero_coherence >= 0.0 else None,
        "zero_stability": round(zero_stability, 6) if zero_stability >= 0.0 else None,
        "zero_heal_priority": round(_safe_float(decision_trace.get("heal_priority", 1.0), 1.0), 6),
        "refine_iterations": refine_iterations if refine_iterations > 0 else None,
        "drift_initial": round(drift_initial, 6) if drift_initial >= 0.0 else None,
        "drift_final": round(drift_final, 6) if drift_final >= 0.0 else None,
        "drift_delta": round(drift_delta, 6),
        "drift_ratio": round(drift_ratio, 6) if drift_ratio >= 0.0 else None,
        "mini_feedback_applied": bool(mini_feedback.get("applied", False)),
        "mini_feedback_beta": round(_safe_float(mini_feedback.get("beta", 0.0), 0.0), 6),
        "mini_feedback_guard": (
            mini_feedback.get("guard_reasons", [])
            if isinstance(mini_feedback.get("guard_reasons"), list)
            else []
        ),
        "mini_feedback_delta": (
            (((mini_feedback.get("weight_update") or {}).get("delta", {}))
             if isinstance(mini_feedback.get("weight_update"), dict) else {})
        ),
        "mini_feedback_success_components": (
            mini_feedback.get("mini_success_components", {})
            if isinstance(mini_feedback.get("mini_success_components"), dict)
            else {}
        ),
        "mini_feedback_law_template_source": str(
            ((mini_feedback.get("law_template_source_summary") or {}).get("latest_source", "internal"))
            if isinstance(mini_feedback.get("law_template_source_summary"), dict)
            else "internal"
        ),
        "mini_feedback_law_template_external_ratio": round(
            _safe_float(
                ((mini_feedback.get("law_template_source_summary") or {}).get("external_ratio", 0.0))
                if isinstance(mini_feedback.get("law_template_source_summary"), dict)
                else 0.0,
                0.0,
            ),
            6,
        ),
        "mini_feedback_law_template_counts": (
            ((mini_feedback.get("law_template_source_summary") or {}).get("counts", {}))
            if isinstance(mini_feedback.get("law_template_source_summary"), dict)
            and isinstance(((mini_feedback.get("law_template_source_summary") or {}).get("counts", {})), dict)
            else {}
        ),
        "decision_trace_sensor_stability_score": round(
            _safe_float(decision_trace.get("sensor_stability_score", 0.0), 0.0), 6
        ),
        "evolution_causal_score_latest": round(
            _safe_float(causal_estimator.get("score", 0.0), 0.0), 6
        ),
        "evolution_causal_confidence": round(
            _safe_float(causal_estimator.get("confidence", 0.2), 0.2), 6
        ),
        "evolution_causal_delta_rate": round(
            _safe_float(causal_estimator.get("delta_rule_update_rate", 0.0), 0.0), 6
        ),
        "mini_feedback_sensor_stability_latest": round(
            _safe_float(
                ((mini_feedback.get("sensor_stability") or {}).get("latest", 0.0))
                if isinstance(mini_feedback.get("sensor_stability"), dict)
                else 0.0,
                0.0,
            ),
            6,
        ),
        "mini_feedback_sensor_stability_avg_7d": round(
            _safe_float(
                ((mini_feedback.get("sensor_stability") or {}).get("avg_7d", 0.0))
                if isinstance(mini_feedback.get("sensor_stability"), dict)
                else 0.0,
                0.0,
            ),
            6,
        ),
        "mini_health_ok": mh_ok,
        "mini_health_errors": len(mh_errors),
        "mini_health_warnings": len(mh_warnings),
        "mini_health_class": mh_class,
        "evolution_mode": str(evolution_control.get("mode", "normal")),
        "evolution_speed": str(evolution_control.get("evolution_speed", "normal")),
        "evolution_speed_reason": str(evolution_control.get("evolution_speed_reason", "")),
        "evolution_speed_reason_flip_level": str(
            evolution_signals.get("evolution_speed_reason_flip_level", "flip_freq_lv0")
        ),
        "evolution_profile": str(evolution_control.get("profile", "balanced")),
        "evolution_beta_target": round(_safe_float(evolution_targets.get("beta", 0.03), 0.03), 6),
        "evolution_alpha_target": round(_safe_float(evolution_targets.get("alpha", 0.05), 0.05), 6),
        "evolution_rule_update_rate": round(_safe_float(evolution_targets.get("rule_update_rate", 1.0), 1.0), 6),
        "evolution_rule_update_rate_reason": str(evolution_signals.get("rule_update_rate_reason", "")),
        "evolution_rule_update_rate_factors": (
            evolution_signals.get("rule_update_rate_factors", {})
            if isinstance(evolution_signals.get("rule_update_rate_factors"), dict)
            else {}
        ),
        "evolution_causal_rate_factor": round(
            _safe_float(evolution_signals.get("causal_rate_factor", 1.0), 1.0), 6
        ),
        "evolution_causal_rate_reason": str(evolution_signals.get("causal_rate_reason", "")),
        "evolution_causal_speed_factor": round(
            _safe_float(evolution_signals.get("causal_speed_factor", 1.0), 1.0), 6
        ),
        "evolution_causal_speed_reason": str(evolution_signals.get("causal_speed_reason", "")),
        "evolution_causal_evolution_bias": round(
            _safe_float(evolution_signals.get("causal_evolution_bias", 0.0), 0.0), 6
        ),
        "evolution_causal_vector": (
            evolution_signals.get("causal_vector", {})
            if isinstance(evolution_signals.get("causal_vector"), dict)
            else {}
        ),
        "evolution_causal_bias_run_length": _safe_int(
            evolution_signals.get("causal_bias_run_length", 0), 0
        ),
        "evolution_causal_bias_flip": str(evolution_signals.get("causal_bias_flip", "none")),
        "evolution_flip_negative_count_7d": _safe_int(
            evolution_signals.get("flip_negative_count_7d", flip7.get("count_7d", 0)),
            0,
        ),
        "evolution_flip_negative_ratio_7d": round(
            _safe_float(
                evolution_signals.get("flip_negative_ratio_7d", flip7.get("ratio_7d", 0.0)),
                0.0,
            ),
            6,
        ),
        "evolution_flip_negative_level_7d": _safe_int(
            evolution_signals.get("causal_flip_slowdown_level", 0),
            0,
        ),
        "evolution_causal_speed_drop_streak": _safe_int(
            evolution_signals.get("causal_speed_drop_streak", 0), 0
        ),
        "evolution_causal_vector_inversion_count": _safe_int(
            evolution_signals.get("causal_vector_inversion_count", 0), 0
        ),
        "evolution_causal_flip_slowdown_applied": bool(
            evolution_signals.get("causal_flip_slowdown_applied", False)
        ),
        "evolution_causal_bias_7d": round(_safe_float(causal_evolution_7d.get("bias_7d", 0.0), 0.0), 6),
        "evolution_causal_speed_7d": round(_safe_float(causal_evolution_7d.get("speed_7d", 1.0), 1.0), 6),
        "evolution_vector_score_stability_7d": round(
            _safe_float(causal_evolution_7d.get("vector_score_stability_7d", 0.0), 0.0), 6
        ),
        "evolution_vector_delta_drift_7d": round(
            _safe_float(causal_evolution_7d.get("vector_delta_drift_7d", 0.0), 0.0), 6
        ),
        "evolution_vector_stability_rate_7d": round(
            _safe_float(causal_evolution_7d.get("vector_stability_rate_7d", 0.0), 0.0), 6
        ),
        "evolution_lag_score_stability": round(
            _safe_float(evolution_signals.get("lag_score_stability", 0.0), 0.0), 6
        ),
        "evolution_lag_delta_drift": round(
            _safe_float(evolution_signals.get("lag_delta_drift", 0.0), 0.0), 6
        ),
        "evolution_lag_stability_rate": round(
            _safe_float(evolution_signals.get("lag_stability_rate", 0.0), 0.0), 6
        ),
        "evolution_causal_confidence_avg_7d": round(
            _safe_float(evolution_signals.get("causal_confidence_avg_7d", 0.2), 0.2), 6
        ),
        "evolution_causal_effect_score_stability": round(
            _safe_float(evolution_signals.get("causal_effect_score_stability", 0.0), 0.0), 6
        ),
        "evolution_causal_effect_delta_drift": round(
            _safe_float(evolution_signals.get("causal_effect_delta_drift", 0.0), 0.0), 6
        ),
        "evolution_causal_effect_stability_rate": round(
            _safe_float(evolution_signals.get("causal_effect_stability_rate", 0.0), 0.0), 6
        ),
        "evolution_freeze": bool(evolution_control.get("freeze", False)),
        "evolution_reason": str(evolution_control.get("reason", "")),
        "evolution_risk_flags": evolution_risk_flags,
        "evolution_law_dependency": str(evolution_trend.get("law_dependency", "internal-stable")),
        "evolution_law_template_source_latest": str(
            evolution_signals.get("law_template_source_latest", "internal")
        ),
        "evolution_law_template_external_ratio_today": round(
            _safe_float(evolution_signals.get("law_template_external_ratio_today", 0.0), 0.0), 6
        ),
        "evolution_law_template_external_ratio_7d_avg": round(
            _safe_float(evolution_signals.get("law_template_external_ratio_7d_avg", 0.0), 0.0), 6
        ),
        "evolution_law_template_external_ratio_14d_avg": round(
            _safe_float(evolution_signals.get("law_template_external_ratio_14d_avg", 0.0), 0.0), 6
        ),
        "evolution_law_template_external_spike": "law_template_external_spike" in evolution_risk_flags,
        "evolution_reasoning_stability": str(evolution_trend.get("reasoning_stability", "high")),
        "evolution_reasoning_stability_latest": round(
            _safe_float(evolution_signals.get("reasoning_stability_latest", 1.0), 1.0), 6
        ),
        "evolution_reasoning_stability_avg_7d": round(
            _safe_float(evolution_signals.get("reasoning_stability_avg_7d", 1.0), 1.0), 6
        ),
        "evolution_reasoning_instability": "reasoning_instability" in evolution_risk_flags,
        "evolution_causal_bias_negative_run": "causal_bias_negative_run" in evolution_risk_flags,
        "evolution_causal_bias_flip_negative": "causal_bias_flip_negative" in evolution_risk_flags,
        "evolution_causal_speed_drop": "causal_speed_drop" in evolution_risk_flags,
        "evolution_causal_vector_inversion": "causal_vector_inversion" in evolution_risk_flags,
        "evolution_causal_flip_negative_high_frequency": "causal_flip_negative_high_frequency" in evolution_risk_flags,
        "evolution_zero_drift_state": str(evolution_trend.get("zero_drift_state", "normal")),
        "evolution_zero_drift_auto_count_30d": _safe_int(
            evolution_signals.get("zero_drift_auto_count_30d", 0), 0
        ),
        "evolution_safe_to_safe_ratio_30d": round(
            _safe_float(evolution_signals.get("safe_to_safe_ratio_30d", 0.0), 0.0), 6
        ),
        "evolution_zero_drift_defrost": bool(evolution_signals.get("zero_drift_defrost", False)),
        "evolution_zero_drift_defrost_mode": str(
            evolution_signals.get("zero_drift_defrost_mode", "stable")
        ),
        "evolution_zero_drift_defrost_reason": str(
            evolution_signals.get("zero_drift_defrost_reason", "")
        ),
    }

    rows = _read_jsonl(history_path)
    # 同日スナップショットは置き換える。
    rows = [r for r in rows if str(r.get("date", "")) != date]
    rows.append(snapshot)
    rows = sorted(rows, key=lambda r: str(r.get("date", "")))
    if keep_days > 0:
        rows = rows[-keep_days:]

    _write_jsonl(history_path, rows)
    return history_path


def main() -> None:
    p = argparse.ArgumentParser(description="Build Scheduler OS daily history (JSONL).")
    p.add_argument("--status-json", default=str(DEFAULT_STATUS_PATH))
    p.add_argument("--heal-json", default=str(DEFAULT_HEAL_PATH))
    p.add_argument("--plan-json", default=str(DEFAULT_PLAN_PATH))
    p.add_argument("--apply-json", default=str(DEFAULT_APPLY_PATH))
    p.add_argument("--mini-feedback-json", default=str(DEFAULT_MINI_FEEDBACK_PATH))
    p.add_argument("--mini-trace-health-json", default=str(DEFAULT_MINI_TRACE_HEALTH_PATH))
    p.add_argument("--evolution-control-json", default=str(DEFAULT_EVOLUTION_CONTROL_PATH))
    p.add_argument("--causal-evolution-log-jsonl", default=str(DEFAULT_CAUSAL_EVOLUTION_LOG_PATH))
    p.add_argument("--civilization-loop-result-json", default=str(DEFAULT_CIVILIZATION_LOOP_RESULT_PATH))
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_PATH))
    p.add_argument("--keep-days", type=int, default=14)
    args = p.parse_args()
    out = build_scheduler_history(
        status_json=Path(args.status_json),
        heal_json=Path(args.heal_json),
        plan_json=Path(args.plan_json),
        apply_json=Path(args.apply_json),
        mini_feedback_json=Path(args.mini_feedback_json),
        mini_trace_health_json=Path(args.mini_trace_health_json),
        evolution_control_json=Path(args.evolution_control_json),
        causal_evolution_log_jsonl=Path(args.causal_evolution_log_jsonl),
        civilization_loop_result_json=Path(args.civilization_loop_result_json),
        history_jsonl=Path(args.history_jsonl),
        keep_days=args.keep_days,
    )
    print(f"scheduler_history={out}")


if __name__ == "__main__":
    main()
