from __future__ import annotations

import argparse
import os
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List
import math

from .causal_credit_estimator import estimate_causal_credit


DEFAULT_STATUS_PATH = Path("no_stall/scheduler/scheduler_status.json")
DEFAULT_HEAL_PATH = Path("no_stall/scheduler/scheduler_heal_result.json")
DEFAULT_HISTORY_PATH = Path("no_stall/scheduler/scheduler_history.jsonl")
DEFAULT_ZERO_API_PATH = Path("no_stall/map_kernel/zero_api_daily_stats.json")
DEFAULT_LONGITUDINAL_PATH = Path("no_stall/map_kernel/kernel_longitudinal_stats.json")
DEFAULT_OUTPUT_PATH = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_WEIGHTS_STATE_PATH = Path("no_stall/scheduler/scheduler_weights.json")
DEFAULT_CAUSAL_CREDIT_LOG_PATH = Path("no_stall/scheduler/causal_credit_log.jsonl")
DEFAULT_CIVILIZATION_LOOP_RESULT_PATH = Path("no_stall/loop/loop_result_v01.json")
DEFAULT_DECISION_PATH = Path("no_stall/scheduler/evolution_control_decision.json")
DEFAULT_LAW_PATH = Path("artifacts/poc_5x3_law.json")
DEFAULT_LAW_SCALE = 0.25
DEFAULT_WEIGHTS = {
    "drift_variance": 0.42,
    "match_rate": 0.18,
    "role_ratio_diff": 0.12,
    "revision_recent": 0.16,
    "failure_count_recent": 0.12,
}
TUNING_ALPHA = 0.05
TUNING_MAX_DELTA = 0.02
TUNING_MIN_WEIGHT = 0.05
TUNING_MAX_WEIGHT = 0.60
ALPHA_MIN = 0.01
ALPHA_MAX = 0.10
ALPHA_STEP = 0.005


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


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


def _append_jsonl_row(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _parse_time_hhmm(text: str, fallback: str = "16:00") -> str:
    m = re.search(r"(\d{1,2}:\d{2})", text or "")
    return m.group(1) if m else fallback


def _shift_time_hhmm(hhmm: str, minutes: int) -> str:
    base = datetime.strptime(hhmm, "%H:%M")
    shifted = base + timedelta(minutes=minutes)
    return shifted.strftime("%H:%M")


def _latest(values: Any, default: float = 0.0) -> float:
    if not isinstance(values, list) or not values:
        return default
    return _safe_float(values[-1], default)


def _role_ratio_diff(role_ratios: Dict[str, Any]) -> float:
    if not isinstance(role_ratios, dict):
        return 0.0
    vals = []
    for k in ("explorer", "stabilizer", "evaluator"):
        vals.append(_latest(role_ratios.get(k, []), 0.0))
    return max(vals) - min(vals) if vals else 0.0


def _revision_recent_count(revision: Dict[str, Any]) -> int:
    if not isinstance(revision, dict):
        return 0
    total = 0
    for key in ("applied", "rejected", "hold"):
        vals = revision.get(key, [])
        if isinstance(vals, list):
            total += sum(_safe_int(v, 0) for v in vals[-3:])
    return total


def _sensor_stability_score(history_rows: List[Dict[str, Any]], drift_var: float) -> float:
    recent = history_rows[-7:]
    vals = [
        _safe_float(r.get("decision_trace_sensor_stability_score", -1.0), -1.0)
        for r in recent
        if isinstance(r, dict)
    ]
    vals = [v for v in vals if v >= 0.0]
    if vals:
        return max(0.0, min(1.0, sum(vals) / len(vals)))
    # fallback: drift variance から近似推定
    return max(0.0, min(1.0, 1.0 - _safe_float(drift_var, 0.0)))


def _select_reasoning_mode(history_rows: List[Dict[str, Any]]) -> tuple[str, str]:
    stability = "mid"
    if history_rows:
        latest = history_rows[-1] if isinstance(history_rows[-1], dict) else {}
        stability = str(latest.get("evolution_reasoning_stability", "mid") or "mid").strip().lower()

    if stability == "low":
        return "safe", f"reasoning_stability={stability}"
    if stability == "high":
        return "fast", f"reasoning_stability={stability}"
    return "stable", f"reasoning_stability={stability if stability else 'mid'}"


def _reasoning_mode_transition_matrix(history_rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    modes = ("safe", "stable", "fast")
    matrix: Dict[str, Dict[str, int]] = {m: {n: 0 for n in modes} for m in modes}
    recent = [r for r in history_rows[-30:] if isinstance(r, dict)]
    seq = [str(r.get("reasoning_mode", "stable") or "stable").strip().lower() for r in recent]
    for a, b in zip(seq, seq[1:]):
        if a in matrix and b in matrix[a]:
            matrix[a][b] += 1
    return matrix


def _safe_to_safe_ratio(matrix: Dict[str, Dict[str, int]]) -> float:
    safe_row = matrix.get("safe", {})
    total = sum(_safe_int(v, 0) for v in safe_row.values())
    if total <= 0:
        return 0.0
    return _safe_int(safe_row.get("safe", 0), 0) / total


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    total = sum(max(0.0, _safe_float(v, 0.0)) for v in weights.values())
    if total <= 0.0:
        n = len(weights)
        return {k: (1.0 / n if n > 0 else 0.0) for k in weights.keys()}
    return {k: max(0.0, _safe_float(v, 0.0)) / total for k, v in weights.items()}


def _load_law_influence(path: Path | None = None) -> float:
    p = path or DEFAULT_LAW_PATH
    if not p.exists():
        return 0.0
    try:
        j = json.loads(p.read_text(encoding="utf-8"))
        ps_raw = float(j.get("proj_scalar", 0.0))
        # allow bypassing the clipping for experiments via env
        bypass_clip = bool(os.environ.get("NO_STALL_LAW_BYPASS_CLIP"))
        if bypass_clip:
            ps_clipped = ps_raw
        else:
            ps_clipped = max(-1.0, min(1.0, ps_raw))

        # scheduler uses the configured default law scale, allow env override for experiments
        try:
            env_scale = os.environ.get("NO_STALL_LAW_SCALE")
            if env_scale is not None:
                scale_used = float(env_scale)
            else:
                scale_used = float(DEFAULT_LAW_SCALE)
        except Exception:
            scale_used = float(DEFAULT_LAW_SCALE)

        final = float(ps_clipped * scale_used)
        # store debug info accessible to other functions in this module
        try:
            globals()['_LAST_LAW_DEBUG'] = {
                'ps_raw': ps_raw,
                'ps_clipped': ps_clipped,
                'scale_used': scale_used,
                'bypass_clip': bypass_clip,
                'final': final,
            }
        except Exception:
            pass
        return final
    except Exception:
        return 0.0


def _clamp_weight(v: float) -> float:
    return max(TUNING_MIN_WEIGHT, min(TUNING_MAX_WEIGHT, _safe_float(v, TUNING_MIN_WEIGHT)))


def _clamp_alpha(v: float) -> float:
    return max(ALPHA_MIN, min(ALPHA_MAX, _safe_float(v, TUNING_ALPHA)))


def _load_weights_state(weights_state_json: Path) -> tuple[Dict[str, float], float]:
    state = _read_json(weights_state_json)
    src = state.get("weights", {}) if isinstance(state.get("weights"), dict) else {}
    merged = {k: _safe_float(src.get(k, DEFAULT_WEIGHTS[k]), DEFAULT_WEIGHTS[k]) for k in DEFAULT_WEIGHTS.keys()}
    merged = {k: _clamp_weight(v) for k, v in merged.items()}
    alpha = _clamp_alpha(state.get("alpha", TUNING_ALPHA))
    return _normalize_weights(merged), alpha


def _save_weights(weights_state_json: Path, weights: Dict[str, float], alpha: float, note: str) -> None:
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "weights": {k: round(_safe_float(v, 0.0), 6) for k, v in weights.items()},
        "alpha": round(_clamp_alpha(alpha), 6),
        "last_update": datetime.now(timezone.utc).date().isoformat(),
        "note": note,
    }
    weights_state_json.parent.mkdir(parents=True, exist_ok=True)
    weights_state_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _avg_abs_delta(history_rows: List[Dict[str, Any]], lookback: int = 7) -> float:
    recent = [r for r in history_rows[-lookback:] if isinstance(r, dict)]
    vals: List[float] = []
    for row in recent:
        d = row.get("decision_trace_weight_delta", {})
        if not isinstance(d, dict):
            continue
        for v in d.values():
            vals.append(abs(_safe_float(v, 0.0)))
    if not vals:
        return 0.0
    return sum(vals) / len(vals)


def _row_success_rate(row: Dict[str, Any], prev_row: Dict[str, Any] | None) -> float:
    shift = _safe_int(row.get("decision_trace_final_shift_minutes", 0), 0)
    failure = _safe_int(row.get("failure_count", 0), 0)
    heal_success = _safe_int(row.get("heal_success", 0), 0)
    drift = _safe_float(row.get("decision_trace_drift_sensor", 0.0), 0.0)
    variance = _safe_float(row.get("decision_trace_variance_sensor", 0.0), 0.0)
    contradiction = _safe_float(row.get("decision_trace_contradiction_sensor", 0.0), 0.0)

    improved = False
    if prev_row is not None:
        improved = (
            drift <= _safe_float(prev_row.get("decision_trace_drift_sensor", drift), drift)
            and variance <= _safe_float(prev_row.get("decision_trace_variance_sensor", variance), variance)
            and contradiction <= _safe_float(prev_row.get("decision_trace_contradiction_sensor", contradiction), contradiction)
        )

    score = 0.0
    if shift == 0:
        score += 0.35
    elif improved:
        score += 0.35
    if heal_success > 0:
        score += 0.25
    if failure == 0:
        score += 0.40
    return min(1.0, max(0.0, score))


def _learn_weights_from_history(
    current_weights: Dict[str, float],
    history_rows: List[Dict[str, Any]],
    *,
    alpha: float = TUNING_ALPHA,
    max_delta: float = TUNING_MAX_DELTA,
) -> tuple[Dict[str, float], Dict[str, Any]]:
    if not history_rows:
        return current_weights, {"applied": False, "reason": "no_history_rows"}

    # Collect "good" rows from recent window.
    recent = [r for r in history_rows[-14:] if isinstance(r, dict)]
    good_components: List[Dict[str, Any]] = []
    prev: Dict[str, Any] | None = None
    for row in recent:
        if _row_success_rate(row, prev) >= 0.7:
            comp = row.get("decision_trace_components", {})
            if isinstance(comp, dict):
                good_components.append(comp)
        prev = row

    if not good_components:
        return current_weights, {"applied": False, "reason": "no_good_rows"}

    # Lower component magnitude on successful days means better signal. Use inverse desirability.
    desirability: Dict[str, float] = {}
    for key in current_weights.keys():
        vals = [_safe_float(c.get(key, 0.0), 0.0) for c in good_components]
        avg = (sum(vals) / len(vals)) if vals else 0.0
        desirability[key] = 1.0 / (1.0 + max(0.0, avg))

    target = _normalize_weights(desirability)
    old = dict(current_weights)
    proposed = {}
    for k in old.keys():
        blended = old[k] * (1.0 - alpha) + target[k] * alpha
        delta = max(-max_delta, min(max_delta, blended - old[k]))
        proposed[k] = _clamp_weight(old[k] + delta)

    proposed = _normalize_weights(proposed)
    return proposed, {
        "applied": True,
        "reason": "history_success_alignment",
        "max_delta": max_delta,
        "good_rows": len(good_components),
        "old": {k: round(v, 6) for k, v in old.items()},
        "new": {k: round(v, 6) for k, v in proposed.items()},
    }


def _next_alpha(alpha_current: float, drift_var: float, avg_abs_delta: float) -> tuple[float, str]:
    a = _clamp_alpha(alpha_current)
    if drift_var < 0.10 and avg_abs_delta < 0.005:
        return _clamp_alpha(a + ALPHA_STEP), "stable_low_drift_low_delta"
    if drift_var > 0.20 or avg_abs_delta > 0.02:
        return _clamp_alpha(a - ALPHA_STEP), "unstable_high_drift_or_delta"
    return a, "middle_zone_no_change"


def _build_causal_credit_entry(
    *,
    payload: Dict[str, Any],
    latest_history: Dict[str, Any],
    evolution_rule_update_rate: float,
) -> Dict[str, Any]:
    decision_trace = payload.get("decision_trace", {}) if isinstance(payload.get("decision_trace"), dict) else {}
    factors = (
        latest_history.get("evolution_rule_update_rate_factors", {})
        if isinstance(latest_history.get("evolution_rule_update_rate_factors"), dict)
        else {}
    )
    base_rate = _safe_float(factors.get("base_rate", evolution_rule_update_rate), evolution_rule_update_rate)
    stability_factor = _safe_float(factors.get("stability_factor", 1.0), 1.0)
    drift_factor = _safe_float(factors.get("drift_factor", 1.0), 1.0)
    spike_factor = _safe_float(factors.get("spike_factor", 1.0), 1.0)
    final_rate = _safe_float(factors.get("final_rate", evolution_rule_update_rate), evolution_rule_update_rate)
    risk_flags = latest_history.get("evolution_risk_flags", [])
    if not isinstance(risk_flags, list):
        risk_flags = []

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "zd_state": str(latest_history.get("evolution_zero_drift_state", "normal") or "normal").lower(),
        "stability_latest": _safe_float(
            latest_history.get("evolution_reasoning_stability_latest", 0.0),
            0.0,
        ),
        "stability_avg_7d": _safe_float(
            latest_history.get("evolution_reasoning_stability_avg_7d", 0.0),
            0.0,
        ),
        "drift_7d": _safe_float(latest_history.get("decision_trace_drift_sensor", 0.0), 0.0),
        "risk_flags": [str(x) for x in risk_flags],
        "rule_update_rate": _safe_float(evolution_rule_update_rate, 0.0),
        "factors": {
            "base_rate": round(base_rate, 6),
            "stability_factor": round(stability_factor, 6),
            "drift_factor": round(drift_factor, 6),
            "spike_factor": round(spike_factor, 6),
            "final_rate": round(final_rate, 6),
        },
        "credit": {
            "stability": round(stability_factor - 1.0, 6),
            "drift": round(drift_factor - 1.0, 6),
            "spike": round(spike_factor - 1.0, 6),
            "external": 0.0,
        },
        "weight": 1.0,
        "reasoning_mode_selected": str(decision_trace.get("reasoning_mode_selected", "stable")),
    }


def build_scheduler_plan(
    *,
    status_json: Path | None = None,
    heal_json: Path | None = None,
    history_jsonl: Path | None = None,
    zero_api_json: Path | None = None,
    longitudinal_json: Path | None = None,
    weights_state_json: Path | None = None,
    output_json: Path | None = None,
    causal_credit_log_jsonl: Path | None = None,
    civilization_loop_result_json: Path | None = None,
) -> Path:
    status = _read_json(status_json or DEFAULT_STATUS_PATH)
    heal = _read_json(heal_json or DEFAULT_HEAL_PATH)
    history_rows = _read_jsonl(history_jsonl or DEFAULT_HISTORY_PATH)
    zero = _read_json(zero_api_json or DEFAULT_ZERO_API_PATH)
    longi = _read_json(longitudinal_json or DEFAULT_LONGITUDINAL_PATH)
    loop_result = _read_json(civilization_loop_result_json or DEFAULT_CIVILIZATION_LOOP_RESULT_PATH)
    weights_state_path = weights_state_json or DEFAULT_WEIGHTS_STATE_PATH
    loop_row = loop_result.get("row", {}) if isinstance(loop_result.get("row"), dict) else {}
    loop_zero = loop_row.get("zero_inference", {}) if isinstance(loop_row.get("zero_inference"), dict) else {}
    loop_zero_sensors = (
        loop_zero.get("sensors", {}) if isinstance(loop_zero.get("sensors"), dict) else {}
    )
    loop_refine = (
        loop_row.get("zero_inference_refine_summary", {})
        if isinstance(loop_row.get("zero_inference_refine_summary"), dict)
        else {}
    )
    zero_drift = _safe_float(loop_zero_sensors.get("drift", -1.0), -1.0)
    zero_coherence = _safe_float(loop_zero_sensors.get("coherence", -1.0), -1.0)
    zero_stability = _safe_float(loop_zero_sensors.get("stability", -1.0), -1.0)
    refine_iterations = _safe_int(loop_refine.get("iterations", 0), 0)
    drift_initial = _safe_float(loop_refine.get("initial_drift", -1.0), -1.0)
    drift_final = _safe_float(loop_refine.get("final_drift", -1.0), -1.0)
    drift_delta = _safe_float(loop_refine.get("drift_delta", 0.0), 0.0)
    drift_ratio = _safe_float(loop_refine.get("drift_ratio", -1.0), -1.0)
    if drift_ratio < 0.0 and drift_initial > 0.0 and drift_final >= 0.0:
        drift_ratio = drift_final / drift_initial

    match_rate = _safe_float(zero.get("match_rate", 0.0), 0.0)
    drift_var = _latest(((longi.get("drift") or {}).get("variance", [])), 0.0)
    sensor_stability_score = _sensor_stability_score(history_rows, drift_var)
    role_diff = _role_ratio_diff(longi.get("role_ratios", {}))
    revision_recent = _revision_recent_count(longi.get("revision", {}))
    failed_count_recent = _safe_int(((status.get("summary") or {}).get("failed", 0)), 0)
    if zero_drift >= 0.0 and zero_drift > 0.25:
        failed_count_recent += 1
    if drift_initial >= 0.0 and drift_initial > 0.4 and drift_delta < 0.15:
        failed_count_recent += 1
    heal_failed = _safe_int(((heal.get("summary") or {}).get("retry_failed", 0)), 0)
    reasoning_mode_selected, reasoning_mode_reason = _select_reasoning_mode(history_rows)
    transition_matrix = _reasoning_mode_transition_matrix(history_rows)
    safe_safe_ratio = _safe_to_safe_ratio(transition_matrix)
    latest_history = history_rows[-1] if history_rows and isinstance(history_rows[-1], dict) else {}
    latest_stability = str(latest_history.get("evolution_reasoning_stability", "mid") or "mid").strip().lower()
    latest_stability_avg_7d = _safe_float(latest_history.get("evolution_reasoning_stability_avg_7d", 1.0), 1.0)
    latest_risk_flags = latest_history.get("evolution_risk_flags", [])
    if not isinstance(latest_risk_flags, list):
        latest_risk_flags = []
    evolution_zero_drift_state = str(latest_history.get("evolution_zero_drift_state", "normal") or "normal").lower()
    evolution_zero_drift_defrost_mode = str(
        latest_history.get("evolution_zero_drift_defrost_mode", "stable") or "stable"
    ).lower()
    evolution_zero_drift_defrost_reason = str(
        latest_history.get("evolution_zero_drift_defrost_reason", "")
    )
    evolution_speed = str(latest_history.get("evolution_speed", "normal") or "normal").lower()
    evolution_speed_reason = str(latest_history.get("evolution_speed_reason", ""))
    evolution_speed_reason_flip_level = str(
        latest_history.get("evolution_speed_reason_flip_level", "flip_freq_lv0") or "flip_freq_lv0"
    )
    evolution_rule_update_rate = _safe_float(latest_history.get("evolution_rule_update_rate", 1.0), 1.0)
    evolution_rule_update_rate_reason = str(latest_history.get("evolution_rule_update_rate_reason", ""))
    causal_log_path = causal_credit_log_jsonl or DEFAULT_CAUSAL_CREDIT_LOG_PATH
    causal_rows = _read_jsonl(causal_log_path)
    causal_estimator = estimate_causal_credit(causal_rows)
    causal_delta = _safe_float(causal_estimator.get("delta_rule_update_rate", 0.0), 0.0)
    causal_applied = bool(causal_estimator.get("applied", False))
    if causal_applied and evolution_rule_update_rate > 0.0:
        evolution_rule_update_rate = max(0.0, min(1.0, evolution_rule_update_rate * (1.0 + causal_delta)))
        evolution_rule_update_rate_reason = (
            f"{evolution_rule_update_rate_reason}|causal_estimator({causal_delta:+.3f})"
            if evolution_rule_update_rate_reason
            else f"causal_estimator({causal_delta:+.3f})"
        )
    zero_drift_auto = False
    zero_drift_reasons: List[str] = []
    if safe_safe_ratio >= 0.55:
        zero_drift_auto = True
        zero_drift_reasons.append(f"safe_to_safe_ratio={safe_safe_ratio:.3f}>=0.55")
    if latest_stability == "low" and latest_stability_avg_7d < 0.60:
        zero_drift_auto = True
        zero_drift_reasons.append(
            f"reasoning_stability=low&avg_7d={latest_stability_avg_7d:.3f}<0.60"
        )
    if "law_template_external_spike" in latest_risk_flags:
        zero_drift_auto = True
        zero_drift_reasons.append("risk_flag=law_template_external_spike")
    if "reasoning_instability" in latest_risk_flags:
        zero_drift_auto = True
        zero_drift_reasons.append("risk_flag=reasoning_instability")
    if zero_drift_auto:
        reasoning_mode_selected = "zero_drift"
        reasoning_mode_reason = f"{reasoning_mode_reason}|auto_zero_drift_trigger"
    if evolution_zero_drift_state == "defrost":
        if evolution_zero_drift_defrost_mode in ("safe", "stable"):
            reasoning_mode_selected = evolution_zero_drift_defrost_mode
        else:
            reasoning_mode_selected = "stable"
        reasoning_mode_reason = f"{reasoning_mode_reason}|zero_drift_defrost"

    # Weighted scoring for Scheduler OS v1.6 (safe self-tuning enabled).
    comp = {
        # Positive: postpone (+), Negative: advance (-)
        "drift_variance": min(max(drift_var / 0.10, 0.0), 2.0),
        "match_rate": min(max((0.60 - match_rate) / 0.60, 0.0), 1.0),
        "role_ratio_diff": min(max(role_diff / 0.25, 0.0), 2.0),
        "revision_recent": min(max(revision_recent / 3.0, 0.0), 2.0),
        "failure_count_recent": min(max((failed_count_recent + heal_failed) / 1.0, 0.0), 2.0),
    }
    weights, alpha_current = _load_weights_state(weights_state_path)
    avg_abs_delta = _avg_abs_delta(history_rows, lookback=7)

    recent_failures = failed_count_recent + heal_failed
    if recent_failures > 0:
        alpha_next = alpha_current
        alpha_reason = "guard_fail_day"
        weight_update = {
            "applied": False,
            "reason": "guard_recent_failures",
            "recent_failures": recent_failures,
            "old": {k: round(v, 6) for k, v in weights.items()},
            "new": {k: round(v, 6) for k, v in weights.items()},
            "alpha_old": round(alpha_current, 6),
            "alpha_new": round(alpha_next, 6),
            "alpha_reason": alpha_reason,
        }
    else:
        alpha_next, alpha_reason = _next_alpha(alpha_current, drift_var, avg_abs_delta)
        weights, weight_update = _learn_weights_from_history(weights, history_rows, alpha=alpha_next)
        weight_update["alpha_old"] = round(alpha_current, 6)
        weight_update["alpha_new"] = round(alpha_next, 6)
        weight_update["alpha_reason"] = alpha_reason
        weight_update["alpha"] = round(alpha_next, 6)

    _save_weights(
        weights_state_path,
        weights,
        alpha_next,
        f"{weight_update.get('reason', '')} / {weight_update.get('alpha_reason', '')}",
    )

    weighted_score = (
        (+weights["drift_variance"] * comp["drift_variance"])
        + (+weights["revision_recent"] * comp["revision_recent"])
        - (+weights["match_rate"] * comp["match_rate"])
        - (+weights["role_ratio_diff"] * comp["role_ratio_diff"])
        - (+weights["failure_count_recent"] * comp["failure_count_recent"])
    )

    reasons: List[str] = []
    if match_rate < 0.60:
        reasons.append("zero_api_match_low")
    if drift_var > 0.10:
        reasons.append("drift_variance_high")
    if revision_recent > 3:
        reasons.append("revision_recent_high")
    if failed_count_recent > 0 or heal_failed > 0:
        reasons.append("task_failures_detected")
    if role_diff > 0.25:
        reasons.append("role_ratio_imbalanced")

    if weighted_score >= 0.55:
        shift_minutes = +30
    elif weighted_score >= 0.20:
        shift_minutes = +15
    elif weighted_score <= -0.55:
        shift_minutes = -30
    elif weighted_score <= -0.20:
        shift_minutes = -15
    else:
        shift_minutes = 0

    # v1は±30分の提案に限定。
    shift_minutes = max(-30, min(30, shift_minutes))
    heal_priority = max(0.1, 1.0 + max(0.0, 0.8 - zero_stability)) if zero_stability >= 0.0 else 1.0
    if drift_initial >= 0.0:
        heal_priority *= 1.0 + (drift_initial * 0.8)
    if refine_iterations > 0:
        heal_priority *= 1.0 + (refine_iterations * 0.1)
    if drift_final >= 0.0 and drift_final < 0.08 and refine_iterations == 1:
        heal_priority *= 0.6

    # Optional: localized nonlinear heal model (experimental A/B testing)
    # Model: extra = a * (drift_initial ** p) * exp(-drift_initial)
    # Applied multiplicatively: heal_priority *= 1 + scale * extra
    try:
        local_model_enabled = str(os.environ.get("NO_STALL_USE_LOCAL_HEAL_MODEL", "")).lower() in ("1", "true", "yes")
        local_model_p = float(os.environ.get("NO_STALL_LOCAL_HEAL_P", "1.5"))
        local_model_a = float(os.environ.get("NO_STALL_LOCAL_HEAL_A", "0.4"))
        local_model_scale = float(os.environ.get("NO_STALL_LOCAL_HEAL_SCALE", "1.0"))
    except Exception:
        local_model_enabled = False
        local_model_p = 1.5
        local_model_a = 0.4
        local_model_scale = 1.0

    local_model_extra = 0.0
    if local_model_enabled and drift_initial >= 0.0:
        try:
            di = max(0.0, float(drift_initial))
            if di > 0.0:
                local_model_extra = float(local_model_a) * (di ** float(local_model_p)) * math.exp(-di)
                # apply as small multiplicative nudge (guard negative)
                heal_priority *= max(0.0, 1.0 + float(local_model_scale) * float(local_model_extra))
        except Exception:
            local_model_extra = 0.0

    # Apply forecast-driven adjustments if scheduler decision contains a drift_forecast
    decision_json = _read_json(DEFAULT_DECISION_PATH)
    if isinstance(decision_json, dict):
        signals = decision_json.get("signals", {}) if isinstance(decision_json.get("signals"), dict) else {}
        df = signals.get("drift_forecast") if isinstance(signals.get("drift_forecast"), dict) else None
        if not df:
            # backward-compat: maybe placed at top-level
            df = decision_json.get("drift_forecast") if isinstance(decision_json.get("drift_forecast"), dict) else None
        if isinstance(df, dict):
            rec_heal = _safe_float(df.get("recommended_heal_factor", 1.0), 1.0)
            # apply multiplicative heal factor
            try:
                heal_priority *= max(0.0, rec_heal)
            except Exception:
                pass

            # incorporate law influence (if present) to slightly bias heal_priority
            try:
                law_infl = _load_law_influence()
                if law_infl:
                    # allow experiments to override the law multiplier (default 0.5)
                    try:
                        law_mult = float(os.environ.get("NO_STALL_LAW_MULTIPLIER", "0.5"))
                    except Exception:
                        law_mult = 0.5
                    # small multiplicative nudge (multiplier adjustable via env)
                    heal_priority *= max(0.0, 1.0 + law_infl * law_mult)

                    # expose debug info from _load_law_influence (if available)
                    ld = globals().get("_LAST_LAW_DEBUG", {}) if isinstance(globals().get("_LAST_LAW_DEBUG", {}), dict) else {}
                    payload["inputs"]["law_influence"] = round(law_infl, 6)
                    payload["decision_trace"]["law_influence"] = round(law_infl, 6)
                    payload["inputs"]["law_raw_proj_scalar"] = round(_safe_float(ld.get("ps_raw", 0.0), 0.0), 6)
                    payload["inputs"]["law_proj_scalar_clipped"] = round(_safe_float(ld.get("ps_clipped", ld.get("ps_raw", 0.0)), 0.0), 6)
                    payload["inputs"]["law_scale_used"] = round(_safe_float(ld.get("scale_used", DEFAULT_LAW_SCALE), DEFAULT_LAW_SCALE), 6)
                    payload["decision_trace"]["law_raw_proj_scalar"] = payload["inputs"]["law_raw_proj_scalar"]
                    payload["decision_trace"]["law_proj_scalar_clipped"] = payload["inputs"]["law_proj_scalar_clipped"]
                    payload["decision_trace"]["law_scale_used"] = payload["inputs"]["law_scale_used"]
            except Exception:
                pass

            # map recommended_mode to internal reasoning_mode hints (soft override)
            rec_mode = str(df.get("recommended_mode", "") or "").strip().lower()
            mode_map = {"rigid": "safe", "stable": "stable", "exploration": "fast"}
            mapped = mode_map.get(rec_mode)
            if mapped:
                reasoning_mode_selected = mapped
                reasoning_mode_reason = f"{reasoning_mode_reason}|forecast_recommended_mode={rec_mode}"

    # Optional: drift coupling from heal_priority into drift update (experimental)
    try:
        env_k = os.environ.get("NO_STALL_DRIFT_COUPLING_K")
        if env_k is not None and str(env_k).strip() != "":
            drift_coupling_k = max(0.0, float(env_k))
        else:
            # fallback: try project config.yaml defaults if present
            try:
                from pathlib import Path
                p0 = Path(__file__).resolve()
                cfgp = None
                # search upward up to 5 levels for config.yaml
                for i in range(1, 6):
                    cand = p0.parents[i] if i < len(p0.parents) else None
                    if cand is None:
                        continue
                    cp = cand / 'config.yaml'
                    if cp.exists():
                        cfgp = cp
                        break
                if cfgp is not None:
                    # prefer YAML loader if available
                    try:
                        import yaml
                        cfg = yaml.safe_load(cfgp.read_text(encoding='utf-8')) or {}
                        v = None
                        if isinstance(cfg, dict):
                            v = cfg.get('defaults', {}).get('drift_coupling_k') if isinstance(cfg.get('defaults'), dict) else None
                            if v is None:
                                v = cfg.get('drift_coupling_k')
                        if v is not None:
                            drift_coupling_k = max(0.0, float(v))
                        else:
                            drift_coupling_k = 0.0
                    except Exception:
                        # fallback to simple regex parse to avoid PyYAML dependency
                        try:
                            import re
                            txt = cfgp.read_text(encoding='utf-8')
                            m = re.search(r'^\s*defaults:\s*$[\s\S]*?^\s*drift_coupling_k\s*:\s*([0-9.eE+\-]+)', txt, flags=re.M)
                            if not m:
                                m = re.search(r'^\s*drift_coupling_k\s*:\s*([0-9.eE+\-]+)', txt, flags=re.M)
                            if m:
                                drift_coupling_k = max(0.0, float(m.group(1)))
                            else:
                                drift_coupling_k = 0.0
                        except Exception:
                            drift_coupling_k = 0.0
                else:
                    drift_coupling_k = 0.0
            except Exception:
                drift_coupling_k = 0.0
    except Exception:
        drift_coupling_k = 0.0

    # compute coupled drift_after if enabled (supports linear and exponential modes)
    drift_after_coupled = None
    drift_delta_coupled = None
    # prefer explicit env var; otherwise fall back to config.yaml defaults (if present)
    env_mode = os.environ.get("NO_STALL_DRIFT_COUPLING_MODE")
    if env_mode is not None and str(env_mode).strip() != "":
        drift_coupling_mode = str(env_mode).strip().lower()
    else:
        try:
            from pathlib import Path
            p0 = Path(__file__).resolve()
            cfgp = None
            for i in range(1, 6):
                cand = p0.parents[i] if i < len(p0.parents) else None
                if cand is None:
                    continue
                cp = cand / 'config.yaml'
                if cp.exists():
                    cfgp = cp
                    break
            if cfgp is not None:
                try:
                    import yaml
                    cfg = yaml.safe_load(cfgp.read_text(encoding='utf-8')) or {}
                    v = None
                    if isinstance(cfg, dict):
                        v = cfg.get('defaults', {}).get('drift_coupling_mode') if isinstance(cfg.get('defaults'), dict) else None
                        if v is None:
                            v = cfg.get('drift_coupling_mode')
                    if v is not None:
                        drift_coupling_mode = str(v).strip().lower()
                    else:
                        drift_coupling_mode = "linear"
                except Exception:
                    try:
                        import re
                        txt = cfgp.read_text(encoding='utf-8')
                        m = re.search(r'^\s*defaults:\s*$[\s\S]*?^\s*drift_coupling_mode\s*:\s*([a-zA-Z0-9_\-]+)', txt, flags=re.M)
                        if not m:
                            m = re.search(r'^\s*drift_coupling_mode\s*:\s*([a-zA-Z0-9_\-]+)', txt, flags=re.M)
                        if m:
                            drift_coupling_mode = m.group(1).strip().lower()
                        else:
                            drift_coupling_mode = "linear"
                    except Exception:
                        drift_coupling_mode = "linear"
            else:
                drift_coupling_mode = "linear"
        except Exception:
            drift_coupling_mode = "linear"
    try:
        if drift_coupling_k > 0.0 and drift_initial >= 0.0:
            base = float(drift_initial)
            k = float(drift_coupling_k)
            hp = float(heal_priority)
            if drift_coupling_mode == 'exp' or drift_coupling_mode == 'exponential':
                try:
                    import math
                    drift_after_coupled = max(0.0, base * math.exp(-k * hp))
                except Exception:
                    drift_after_coupled = max(0.0, base - k * hp)
            else:
                # linear fallback
                drift_after_coupled = max(0.0, base - k * hp)
            drift_delta_coupled = base - drift_after_coupled
    except Exception:
        drift_after_coupled = None
        drift_delta_coupled = None

    default_times = {
        "NoStall_ZeroAPIDashboard": "16:25",
        "NoStall_KernelRevision": "16:30",
        "NoStall_KernelLongitudinal": "16:45",
    }
    task_index: Dict[str, Dict[str, Any]] = {}
    for t in status.get("tasks", []) if isinstance(status.get("tasks"), list) else []:
        if isinstance(t, dict):
            task_index[str(t.get("name", ""))] = t

    proposed_changes = []
    for task_name, fallback_hhmm in default_times.items():
        row = task_index.get(task_name, {})
        current_time = _parse_time_hhmm(str(row.get("next_run_time", "")), fallback_hhmm)
        recommended_time = _shift_time_hhmm(current_time, shift_minutes)
        proposed_changes.append(
            {
                "task": task_name,
                "current_time": current_time,
                "recommended_time": recommended_time,
                "shift_minutes": shift_minutes,
                "reason": ", ".join(reasons) if reasons else "stable_keep_current",
            }
        )

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": "proposal_only",
        "reasoning_mode_selected": reasoning_mode_selected,
        "reasoning_mode_reason": reasoning_mode_reason,
        "inputs": {
            "zero_api_match_rate": match_rate,
            "drift_variance": drift_var,
            "sensor_stability_score": round(sensor_stability_score, 6),
            "avg_abs_weight_delta_7d": round(avg_abs_delta, 6),
            "evolution_speed": evolution_speed,
            "evolution_speed_reason": evolution_speed_reason,
            "evolution_speed_reason_flip_level": evolution_speed_reason_flip_level,
            "rule_update_rate": round(evolution_rule_update_rate, 6),
            "rule_update_rate_reason": evolution_rule_update_rate_reason,
            "causal_credit_score": _safe_float(causal_estimator.get("score", 0.0), 0.0),
            "causal_credit_confidence": _safe_float(causal_estimator.get("confidence", 0.2), 0.2),
            "causal_credit_delta_rule_update_rate": _safe_float(
                causal_estimator.get("delta_rule_update_rate", 0.0), 0.0
            ),
            "role_ratio_diff": role_diff,
            "revision_recent": revision_recent,
            "failure_count_recent": failed_count_recent,
            "heal_retry_failed": heal_failed,
            "zero_drift": round(zero_drift, 6) if zero_drift >= 0.0 else None,
            "zero_coherence": round(zero_coherence, 6) if zero_coherence >= 0.0 else None,
            "zero_stability": round(zero_stability, 6) if zero_stability >= 0.0 else None,
            "refine_iterations": refine_iterations if refine_iterations > 0 else None,
            "drift_initial": round(drift_initial, 6) if drift_initial >= 0.0 else None,
            "drift_final": round(drift_final, 6) if drift_final >= 0.0 else None,
            "drift_delta": round(drift_delta, 6),
            "drift_ratio": round(drift_ratio, 6) if drift_ratio >= 0.0 else None,
        },
        "decision_trace": {
            "weights": weights,
            "components": comp,
            "weighted_score": round(weighted_score, 6),
            "final_shift_minutes": shift_minutes,
            "reasoning_mode_selected": reasoning_mode_selected,
            "reasoning_mode_reason": reasoning_mode_reason,
            "zero_drift_auto": zero_drift_auto,
            "zero_drift_reason": " | ".join(zero_drift_reasons) if zero_drift_reasons else "",
            "zero_drift_defrost": evolution_zero_drift_state == "defrost",
            "zero_drift_defrost_mode": evolution_zero_drift_defrost_mode,
            "zero_drift_defrost_reason": evolution_zero_drift_defrost_reason,
            "evolution_speed": evolution_speed,
            "evolution_speed_reason": evolution_speed_reason,
            "evolution_speed_reason_flip_level": evolution_speed_reason_flip_level,
            "rule_update_rate": round(evolution_rule_update_rate, 6),
            "rule_update_rate_reason": evolution_rule_update_rate_reason,
            "causal_credit_estimator": causal_estimator,
            "safe_to_safe_ratio_30d": round(safe_safe_ratio, 6),
            "reasoning_stability_latest": latest_stability,
            "reasoning_stability_avg_7d": round(latest_stability_avg_7d, 6),
            "sensor_stability_score": round(sensor_stability_score, 6),
            "zero_drift": round(zero_drift, 6) if zero_drift >= 0.0 else None,
            "zero_coherence": round(zero_coherence, 6) if zero_coherence >= 0.0 else None,
            "zero_stability": round(zero_stability, 6) if zero_stability >= 0.0 else None,
            "refine_iterations": refine_iterations if refine_iterations > 0 else None,
            "drift_initial": round(drift_initial, 6) if drift_initial >= 0.0 else None,
            "drift_final": round(drift_final, 6) if drift_final >= 0.0 else None,
            "drift_delta": round(drift_delta, 6),
            "drift_ratio": round(drift_ratio, 6) if drift_ratio >= 0.0 else None,
            "heal_priority": round(heal_priority, 6),
            "reason": ", ".join(reasons) if reasons else "stable_keep_current",
            "weight_update": weight_update,
        },
        "proposed_changes": proposed_changes,
        "rule_update_rate": round(evolution_rule_update_rate, 6),
        "rule_update_rate_reason": evolution_rule_update_rate_reason,
        "notes": "No changes applied (proposal mode).",
    }
    # TEST-HOOK: ensure any injected/refined initial_drift from the
    # civilization loop is visible to scheduler inputs (non-destructive).
    try:
        if isinstance(loop_row.get("zero_inference_refine_summary", {}), dict):
            li = loop_row.get("zero_inference_refine_summary", {}).get("initial_drift", None)
            if li is not None:
                try:
                    payload["inputs"]["drift_initial"] = round(_safe_float(li, 0.0), 6)
                except Exception:
                    payload["inputs"]["drift_initial"] = _safe_float(li, 0.0)
                payload["inputs"].setdefault("zero_inference_refine_summary", {})["initial_drift"] = payload["inputs"]["drift_initial"]
                payload["decision_trace"]["drift_initial"] = payload["inputs"]["drift_initial"]
    except Exception:
        pass
    # Persist drift_forecast from latest scheduler decision if present
    try:
        if isinstance(decision_json, dict):
            signals = decision_json.get("signals", {}) if isinstance(decision_json.get("signals"), dict) else {}
            df = signals.get("drift_forecast") if isinstance(signals.get("drift_forecast"), dict) else None
            if not df:
                df = decision_json.get("drift_forecast") if isinstance(decision_json.get("drift_forecast"), dict) else None
            if isinstance(df, dict):
                # add to inputs
                payload["inputs"]["drift_forecast"] = _safe_float(df.get("forecast_drift", None), None)
                payload["inputs"]["drift_forecast_confidence"] = _safe_float(df.get("forecast_confidence", None), None)
                payload["inputs"]["drift_forecast_risk"] = str(df.get("risk_level", "")) if df.get("risk_level") is not None else None
                payload["inputs"]["drift_forecast_recommended_mode"] = str(df.get("recommended_mode", ""))
                payload["inputs"]["drift_forecast_recommended_heal_factor"] = _safe_float(df.get("recommended_heal_factor", 1.0), 1.0)
                # add to decision_trace for auditing
                payload["decision_trace"]["drift_forecast"] = {
                    "forecast_drift": round(_safe_float(df.get("forecast_drift", 0.0), 0.0), 6),
                    "forecast_confidence": round(_safe_float(df.get("forecast_confidence", 0.0), 0.0), 6),
                    "risk_level": str(df.get("risk_level", "")),
                    "recommended_mode": str(df.get("recommended_mode", "")),
                    "recommended_heal_factor": round(_safe_float(df.get("recommended_heal_factor", 1.0), 1.0), 6),
                }
    except Exception:
        pass

    # Expose law influence and forecast-driven heal_info for auditing
    try:
        law_infl = _load_law_influence()
        ld = globals().get("_LAST_LAW_DEBUG", {}) if isinstance(globals().get("_LAST_LAW_DEBUG", {}), dict) else {}
        if law_infl:
            payload["inputs"]["law_influence"] = round(law_infl, 6)
            payload["decision_trace"]["law_influence"] = round(law_infl, 6)
            payload["inputs"]["law_raw_proj_scalar"] = round(_safe_float(ld.get("ps_raw", 0.0), 0.0), 6)
            payload["inputs"]["law_proj_scalar_clipped"] = round(_safe_float(ld.get("ps_clipped", ld.get("ps_raw", 0.0)), 0.0), 6)
            payload["inputs"]["law_scale_used"] = round(_safe_float(ld.get("scale_used", DEFAULT_LAW_SCALE), DEFAULT_LAW_SCALE), 6)
            payload["decision_trace"]["law_raw_proj_scalar"] = payload["inputs"]["law_raw_proj_scalar"]
            payload["decision_trace"]["law_proj_scalar_clipped"] = payload["inputs"]["law_proj_scalar_clipped"]
            payload["decision_trace"]["law_scale_used"] = payload["inputs"]["law_scale_used"]
    except Exception:
        law_infl = 0.0

    # forecast influence (recommended heal factor) if present in latest decision
    forecast_infl = 1.0
    try:
        decj = _read_json(DEFAULT_DECISION_PATH)
        signals = decj.get("signals", {}) if isinstance(decj.get("signals"), dict) else {}
        df2 = signals.get("drift_forecast") if isinstance(signals.get("drift_forecast"), dict) else None
        if not df2:
            df2 = decj.get("drift_forecast") if isinstance(decj.get("drift_forecast"), dict) else None
        if isinstance(df2, dict):
            forecast_infl = _safe_float(df2.get("recommended_heal_factor", 1.0), 1.0)
    except Exception:
        forecast_infl = 1.0

    try:
        # expose local model debug values into inputs/decision_trace when present
        try:
            payload["inputs"]["local_heal_model_enabled"] = bool(local_model_enabled)
            payload["inputs"]["local_heal_model_p"] = round(float(local_model_p), 6)
            payload["inputs"]["local_heal_model_a"] = round(float(local_model_a), 6)
            payload["inputs"]["local_heal_model_scale"] = round(float(local_model_scale), 6)
            payload["inputs"]["local_heal_model_extra"] = round(float(local_model_extra), 6)
            # drift coupling debug fields
            payload["inputs"]["drift_coupling_k"] = round(float(drift_coupling_k), 6) if drift_coupling_k is not None else 0.0
            payload["inputs"]["drift_coupling_mode"] = str(drift_coupling_mode)
            payload["inputs"]["drift_after_coupled"] = round(float(drift_after_coupled), 6) if drift_after_coupled is not None else None
            payload["inputs"]["drift_delta_coupled"] = round(float(drift_delta_coupled), 6) if drift_delta_coupled is not None else None
        except Exception:
            pass

        payload["decision_trace"]["heal_info"] = {
            "heal_priority": round(heal_priority, 6),
            "law_influence": round(float(law_infl), 6),
            "forecast_influence": round(float(forecast_infl), 6),
            "local_model_enabled": bool(local_model_enabled),
            "local_model_p": round(float(local_model_p), 6),
            "local_model_a": round(float(local_model_a), 6),
            "local_model_scale": round(float(local_model_scale), 6),
            "local_model_extra": round(float(local_model_extra), 6),
            # drift coupling outputs
            "drift_coupling_k": round(float(drift_coupling_k), 6) if drift_coupling_k is not None else 0.0,
            "drift_coupling_mode": str(drift_coupling_mode),
            "drift_after_coupled": round(float(drift_after_coupled), 6) if drift_after_coupled is not None else None,
            "drift_delta_coupled": round(float(drift_delta_coupled), 6) if drift_delta_coupled is not None else None,
        }
    except Exception:
        pass

    out = output_json or DEFAULT_OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    causal_entry = _build_causal_credit_entry(
        payload=payload,
        latest_history=latest_history if isinstance(latest_history, dict) else {},
        evolution_rule_update_rate=evolution_rule_update_rate,
    )
    _append_jsonl_row(causal_log_path, causal_entry)
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Build Scheduler OS dynamic plan (proposal mode).")
    p.add_argument("--status-json", default=str(DEFAULT_STATUS_PATH))
    p.add_argument("--heal-json", default=str(DEFAULT_HEAL_PATH))
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_PATH))
    p.add_argument("--zero-api-json", default=str(DEFAULT_ZERO_API_PATH))
    p.add_argument("--longitudinal-json", default=str(DEFAULT_LONGITUDINAL_PATH))
    p.add_argument("--weights-state-json", default=str(DEFAULT_WEIGHTS_STATE_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--causal-credit-log-jsonl", default=str(DEFAULT_CAUSAL_CREDIT_LOG_PATH))
    p.add_argument("--civilization-loop-result-json", default=str(DEFAULT_CIVILIZATION_LOOP_RESULT_PATH))
    args = p.parse_args()
    out = build_scheduler_plan(
        status_json=Path(args.status_json),
        heal_json=Path(args.heal_json),
        history_jsonl=Path(args.history_jsonl),
        zero_api_json=Path(args.zero_api_json),
        longitudinal_json=Path(args.longitudinal_json),
        weights_state_json=Path(args.weights_state_json),
        output_json=Path(args.output_json),
        causal_credit_log_jsonl=Path(args.causal_credit_log_jsonl),
        civilization_loop_result_json=Path(args.civilization_loop_result_json),
    )
    print(f"scheduler_plan={out}")


if __name__ == "__main__":
    main()
