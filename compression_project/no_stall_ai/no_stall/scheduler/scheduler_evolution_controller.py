
from __future__ import annotations

# --- Drift Forecast 連携 ---
import sys
from pathlib import Path as _Path
_DF_PATH = _Path(__file__).parent.parent.parent / "drift_forecast.py"
if _DF_PATH.exists() and str(_DF_PATH.parent) not in sys.path:
    sys.path.insert(0, str(_DF_PATH.parent))
try:
    import drift_forecast
except ImportError:
    drift_forecast = None

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_HISTORY_PATH = Path("no_stall/scheduler/scheduler_history.jsonl")
DEFAULT_MINI_TRACE_HEALTH_PATH = Path("no_stall/scheduler/mini_trace_health.json")
DEFAULT_MINI_FEEDBACK_PATH = Path("no_stall/scheduler/mini_feedback_report.json")
DEFAULT_WEIGHTS_STATE_PATH = Path("no_stall/scheduler/scheduler_weights.json")
DEFAULT_PREV_DECISION_PATH = Path("no_stall/scheduler/evolution_control_decision.json")
DEFAULT_CONFIG_PATH = Path("no_stall/scheduler/evolution_config.json")
DEFAULT_PROFILE_DIR = Path("no_stall/scheduler/evolution_profiles")
DEFAULT_OUTPUT_PATH = Path("no_stall/scheduler/evolution_control_decision.json")
DEFAULT_CAUSAL_EVOLUTION_LOG_PATH = Path("no_stall/scheduler/causal_evolution_log.jsonl")

DEFAULT_CONFIG: Dict[str, Any] = {
    "boost_conditions": {
        "feedback_applied_streak_min": 3,
        "health_green_streak_min": 3,
        "drift_7d_lt": 0.12,
        "weight_delta_std_7d_lt": 0.015,
    },
    "slowdown_conditions": {
        "warnings_gt": 1,
        "feedback_guard_contains": "drift_guard",
        "drift_7d_gt": 0.22,
    },
    "freeze_conditions": {
        "errors_gt": 0,
        "feedback_false_streak_gte": 5,
        "weight_delta_sum_3d_gt": 0.10,
    },
    "defrost_conditions": {
        "health_green_streak_gte": 2,
        "drift_3d_lt": 0.18,
    },
    "targets": {
        "normal": {"beta": 0.03},
        "boost": {"beta": 0.08, "alpha_step_up": 0.005},
        "slowdown": {"beta": 0.0, "alpha_cap": 0.03},
        "freeze": {"beta": 0.0, "alpha_cap": 0.03},
    },
    "ranges": {
        "alpha_min": 0.01,
        "alpha_max": 0.10,
        "beta_min": 0.00,
        "beta_max": 0.08,
    },
    "law_template_conditions": {
        "external_spike_delta_gt": 0.25,
        "dependency_internal_lt": 0.20,
        "dependency_external_gt": 0.80,
    },
    "reasoning_stability_conditions": {
        "low_lt": 0.60,
        "mid_lt": 0.80,
        "instability_latest_lt": 0.55,
    },
    "causal_control": {
        "enabled": True,
        "epsilon": 0.04,
        "k_positive": 0.15,
        "k_negative": 0.20,
        "factor_min": 0.80,
        "factor_max": 1.20,
        "confidence_gate_min": 0.20,
        "w_score_stability": 0.40,
        "w_delta_drift_inverse": 0.30,
        "w_stability_rate": 0.30,
    },
    "causal_evolution": {
        "enabled": True,
        "k_bias": 0.15,
        "factor_min": 0.85,
        "factor_max": 1.15,
        "confidence_gate_min": 0.20,
        "w_score_stability": 0.34,
        "w_delta_drift_inverse": 0.33,
        "w_stability_rate": 0.33,
    },
}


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


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge_dict(out[k], v)  # type: ignore[arg-type]
        else:
            out[k] = v
    return out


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


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        return


def _std(vals: List[float]) -> float:
    if not vals:
        return 0.0
    mean = sum(vals) / len(vals)
    return (sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5


def _corr(xs: List[float], ys: List[float]) -> float:
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 0.0 or vy <= 0.0:
        return 0.0
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return cov / ((vx ** 0.5) * (vy ** 0.5))


def _lag_corr(xs: List[float], ys: List[float], lag: int = 1) -> float:
    if lag <= 0:
        return _corr(xs, ys)
    if len(xs) <= lag or len(ys) <= lag:
        return 0.0
    return _corr(xs[:-lag], ys[lag:])


def _build_causal_lag_signals(history: List[Dict[str, Any]]) -> Dict[str, float]:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    score = [_safe_float(h.get("evolution_causal_score_latest", 0.0), 0.0) for h in recent]
    delta = [_safe_float(h.get("evolution_causal_delta_rate", 0.0), 0.0) for h in recent]
    stability = [_safe_float(h.get("evolution_reasoning_stability_latest", 0.0), 0.0) for h in recent]
    drift = [_safe_float(h.get("decision_trace_drift_sensor", 0.0), 0.0) for h in recent]
    rate = [_safe_float(h.get("evolution_rule_update_rate", 1.0), 1.0) for h in recent]
    conf = [_safe_float(h.get("evolution_causal_confidence", 0.2), 0.2) for h in recent]
    conf = [max(0.0, min(1.0, c)) for c in conf]
    conf_latest = conf[-1] if conf else 0.2
    conf_avg_7d = (sum(conf[-7:]) / len(conf[-7:])) if conf[-7:] else conf_latest
    return {
        "lag_score_stability": _lag_corr(score, stability, lag=1),
        "lag_delta_drift": _lag_corr(delta, drift, lag=1),
        "lag_stability_rate": _lag_corr(stability, rate, lag=1),
        "causal_confidence_latest": conf_latest,
        "causal_confidence_avg_7d": conf_avg_7d,
    }


def _sign(v: Any, eps: float = 1e-12) -> int:
    x = _safe_float(v, 0.0)
    if x > eps:
        return 1
    if x < -eps:
        return -1
    return 0


def _build_v32_causal_risk_signals(
    history: List[Dict[str, Any]],
    current_bias: float,
    current_speed: float,
    current_vector: Dict[str, Any],
) -> Dict[str, Any]:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    prev_biases = [_safe_float(h.get("evolution_causal_evolution_bias", 0.0), 0.0) for h in recent]
    prev_speeds = [_safe_float(h.get("evolution_causal_speed_factor", 1.0), 1.0) for h in recent]
    prev_vector = (
        (recent[-1].get("evolution_causal_vector", {}) if recent else {})
        if isinstance((recent[-1].get("evolution_causal_vector", {}) if recent else {}), dict)
        else {}
    )

    current_sign = _sign(current_bias)
    run_len = 0
    if current_sign != 0:
        run_len = current_sign
        n = 1
        for b in reversed(prev_biases):
            if _sign(b) == current_sign:
                n += 1
            else:
                break
        run_len = current_sign * n

    prev_sign = _sign(prev_biases[-1]) if prev_biases else 0
    flip_event = "none"
    if prev_sign > 0 and current_sign < 0:
        flip_event = "positive_to_negative"
    elif prev_sign < 0 and current_sign > 0:
        flip_event = "negative_to_positive"

    speed_seq = prev_speeds + [_safe_float(current_speed, 1.0)]
    speed_drop_streak = 0
    for i in range(len(speed_seq) - 1, 0, -1):
        if speed_seq[i] < speed_seq[i - 1]:
            speed_drop_streak += 1
        else:
            break

    inversion_count = 0
    for k in ("score_stability", "delta_drift", "stability_rate"):
        ps = _sign(prev_vector.get(k, 0.0))
        cs = _sign(current_vector.get(k, 0.0))
        if ps != 0 and cs != 0 and ps != cs:
            inversion_count += 1

    return {
        "causal_bias_run_length": run_len,
        "causal_bias_flip": flip_event,
        "causal_speed_drop_streak": speed_drop_streak,
        "causal_vector_inversion_count": inversion_count,
        "causal_bias_negative_run": bool(run_len <= -3),
        "causal_bias_flip_negative": bool(flip_event == "positive_to_negative"),
        "causal_bias_flip_positive": bool(flip_event == "negative_to_positive"),
        "causal_speed_drop": bool(speed_drop_streak >= 2 and _safe_float(current_speed, 1.0) <= 0.85),
        "causal_vector_inversion": bool(inversion_count >= 2),
    }


def _flip_negative_stats_7d(
    history: List[Dict[str, Any]],
    *,
    current_flip_negative: bool,
) -> tuple[int, float]:
    # 当日判定を含めるため、直近6日 + 当日(現在判定) で7日窓を作る。
    recent = [h for h in history[-6:] if isinstance(h, dict)]
    count = 0
    for h in recent:
        if str(h.get("evolution_causal_bias_flip", "none")) == "positive_to_negative":
            count += 1
    if current_flip_negative:
        count += 1
    total = len(recent) + 1
    ratio = (float(count) / float(total)) if total > 0 else 0.0
    return count, ratio


def _label_flip_level(level: int) -> str:
    if level >= 2:
        return "flip_freq_lv2"
    if level == 1:
        return "flip_freq_lv1"
    return "flip_freq_lv0"


def _merge_reason_label(reason: str, label: str) -> str:
    base = str(reason or "").strip()
    lab = str(label or "").strip()
    if not lab:
        return base
    if not base:
        return lab
    parts = [p for p in base.split("|") if p]
    if lab not in parts:
        parts.append(lab)
    return "|".join(parts)


def _avg(history: List[Dict[str, Any]], key: str, n: int) -> float:
    recent = history[-n:]
    vals = [_safe_float(r.get(key, 0.0), 0.0) for r in recent if isinstance(r, dict)]
    return (sum(vals) / len(vals)) if vals else 0.0


def _law_dependency_label(ratio_14d: float, cfg: Dict[str, Any]) -> str:
    law_cfg = cfg.get("law_template_conditions", {}) if isinstance(cfg.get("law_template_conditions"), dict) else {}
    internal_lt = _safe_float(law_cfg.get("dependency_internal_lt", 0.20), 0.20)
    external_gt = _safe_float(law_cfg.get("dependency_external_gt", 0.80), 0.80)
    if ratio_14d < internal_lt:
        return "internal-stable"
    if ratio_14d > external_gt:
        return "external-dominant"
    return "mixed"


def _reasoning_stability_label(avg_7d: float, cfg: Dict[str, Any]) -> str:
    rs_cfg = (
        cfg.get("reasoning_stability_conditions", {})
        if isinstance(cfg.get("reasoning_stability_conditions"), dict)
        else {}
    )
    low_lt = _safe_float(rs_cfg.get("low_lt", 0.60), 0.60)
    mid_lt = _safe_float(rs_cfg.get("mid_lt", 0.80), 0.80)
    if avg_7d < low_lt:
        return "low"
    if avg_7d < mid_lt:
        return "mid"
    return "high"


def _safe_to_safe_stats_30d(history: List[Dict[str, Any]]) -> tuple[float, int]:
    recent = [r for r in history[-30:] if isinstance(r, dict)]
    modes = [str(r.get("reasoning_mode", "stable") or "stable").strip().lower() for r in recent]
    safe_total = 0
    safe_to_safe = 0
    for a, b in zip(modes, modes[1:]):
        if a == "safe":
            safe_total += 1
            if b == "safe":
                safe_to_safe += 1
    if safe_total <= 0:
        return 0.0, 0
    return safe_to_safe / safe_total, safe_total


def _streak_true(history: List[Dict[str, Any]], key: str) -> int:
    streak = 0
    for row in reversed(history):
        if bool(row.get(key, False)):
            streak += 1
        else:
            break
    return streak


def _streak_value(history: List[Dict[str, Any]], key: str, target: str) -> int:
    streak = 0
    for row in reversed(history):
        if str(row.get(key, "")) == target:
            streak += 1
        else:
            break
    return streak


def _sum_abs_weight_delta(history: List[Dict[str, Any]], days: int) -> float:
    total = 0.0
    for row in history[-days:]:
        d = row.get("decision_trace_weight_delta", {})
        if not isinstance(d, dict):
            continue
        total += sum(abs(_safe_float(v, 0.0)) for v in d.values())
    return total


def _weight_delta_std_7d(history: List[Dict[str, Any]]) -> float:
    vals: List[float] = []
    for row in history[-7:]:
        d = row.get("decision_trace_weight_delta", {})
        if not isinstance(d, dict):
            continue
        vals.extend([_safe_float(v, 0.0) for v in d.values()])
    return _std(vals)


def evaluate_evolution_control(
    *,
    history_jsonl: Path | None = None,
    mini_trace_health_json: Path | None = None,
    mini_feedback_json: Path | None = None,
    weights_state_json: Path | None = None,
    prev_decision_json: Path | None = None,
    config_json: Path | None = None,
    profile: str = "balanced",
    profile_dir: Path | None = None,
    output_json: Path | None = None,
    causal_evolution_log_jsonl: Path | None = None,
) -> Dict[str, Any]:
    history = _read_jsonl(history_jsonl or DEFAULT_HISTORY_PATH)
    health = _read_json(mini_trace_health_json or DEFAULT_MINI_TRACE_HEALTH_PATH)
    feedback = _read_json(mini_feedback_json or DEFAULT_MINI_FEEDBACK_PATH)
    weights_state = _read_json(weights_state_json or DEFAULT_WEIGHTS_STATE_PATH)
    prev = _read_json(prev_decision_json or DEFAULT_PREV_DECISION_PATH)
    user_config_path = config_json or DEFAULT_CONFIG_PATH
    user_config = _read_json(user_config_path)
    cfg = _merge_dict(DEFAULT_CONFIG, user_config)

    profile_name = str(profile or "balanced").strip().lower()
    if profile_name:
        profile_path = (profile_dir or DEFAULT_PROFILE_DIR) / f"{profile_name}.json"
        profile_cfg = _read_json(profile_path)
        if profile_cfg:
            cfg = _merge_dict(cfg, profile_cfg)

    # --- Drift Forecast 予測値注入 ---
    drift_forecast_result = None
    if drift_forecast is not None:
        try:
            drift_forecast_result = drift_forecast.forecast_drift(history)
        except Exception as e:
            drift_forecast_result = {"error": str(e)}

    current_alpha = _safe_float(weights_state.get("alpha", 0.05), 0.05)
    feedback_applied_streak = _streak_true(history, "mini_feedback_applied")
    health_green_streak = _streak_value(history, "mini_health_class", "green")
    feedback_false_streak = _streak_value(history, "mini_feedback_applied", "False")
    if feedback_false_streak == 0:
        feedback_false_streak = 0
        for row in reversed(history):
            if not bool(row.get("mini_feedback_applied", False)):
                feedback_false_streak += 1
            else:
                break

    drift_7d = _avg(history, "decision_trace_drift_sensor", 7)
    drift_3d = _avg(history, "decision_trace_drift_sensor", 3)
    delta_std_7d = _weight_delta_std_7d(history)
    delta_sum_3d = _sum_abs_weight_delta(history, 3)
    ext_ratio_7d_avg = _avg(history, "mini_feedback_law_template_external_ratio", 7)
    ext_ratio_14d_avg = _avg(history, "mini_feedback_law_template_external_ratio", 14)
    zero_drift_auto_count_30d = sum(
        1 for r in history[-30:] if isinstance(r, dict) and bool(r.get("zero_drift_auto", False))
    )
    safe_to_safe_ratio_30d, safe_transition_total_30d = _safe_to_safe_stats_30d(history)

    warnings = health.get("warnings", [])
    errors = health.get("errors", [])
    if not isinstance(warnings, list):
        warnings = []
    if not isinstance(errors, list):
        errors = []
    mini_health_green = bool(health.get("ok", False)) and len(warnings) == 0 and len(errors) == 0
    feedback_guards = feedback.get("guard_reasons", [])
    if not isinstance(feedback_guards, list):
        feedback_guards = []
    law_src_summary = (
        feedback.get("law_template_source_summary", {})
        if isinstance(feedback.get("law_template_source_summary"), dict)
        else {}
    )
    ext_ratio_today = _safe_float(
        law_src_summary.get(
            "external_ratio",
            history[-1].get("mini_feedback_law_template_external_ratio", 0.0) if history else 0.0,
        ),
        0.0,
    )
    law_template_source_latest = str(
        law_src_summary.get(
            "latest_source",
            history[-1].get("mini_feedback_law_template_source", "internal") if history else "internal",
        )
    )
    law_dependency = _law_dependency_label(ext_ratio_14d_avg, cfg)
    rs_cfg = (
        cfg.get("reasoning_stability_conditions", {})
        if isinstance(cfg.get("reasoning_stability_conditions"), dict)
        else {}
    )
    rs_fallback_latest = (
        history[-1].get("mini_feedback_sensor_stability_latest", 1.0) if history else 1.0
    )
    rs_fallback_avg = _avg(history, "mini_feedback_sensor_stability_avg_7d", 7)
    if rs_fallback_avg <= 0.0:
        rs_fallback_avg = _avg(history, "decision_trace_sensor_stability_score", 7)
    if rs_fallback_avg <= 0.0:
        rs_fallback_avg = _safe_float(rs_fallback_latest, 1.0)
    sensor_stability = (
        feedback.get("sensor_stability", {}) if isinstance(feedback.get("sensor_stability"), dict) else {}
    )
    reasoning_stability_latest = _safe_float(
        sensor_stability.get("latest", rs_fallback_latest),
        _safe_float(rs_fallback_latest, 1.0),
    )
    reasoning_stability_avg_7d = _safe_float(
        sensor_stability.get("avg_7d", rs_fallback_avg),
        _safe_float(rs_fallback_avg, 1.0),
    )
    reasoning_stability = _reasoning_stability_label(reasoning_stability_avg_7d, cfg)
    causal_lag = _build_causal_lag_signals(history)

    risk_flags: List[str] = []
    freeze_trigger = False
    causal_flip_slowdown_applied = False

    freeze_cfg = cfg.get("freeze_conditions", {}) if isinstance(cfg.get("freeze_conditions"), dict) else {}
    if len(errors) > int(freeze_cfg.get("errors_gt", 0)):
        freeze_trigger = True
        risk_flags.append("errors_present")
    if feedback_false_streak >= int(freeze_cfg.get("feedback_false_streak_gte", 5)):
        freeze_trigger = True
        risk_flags.append("feedback_false_streak>=5")
    if delta_sum_3d > _safe_float(freeze_cfg.get("weight_delta_sum_3d_gt", 0.10), 0.10):
        freeze_trigger = True
        risk_flags.append("weight_delta_sum_3d>0.10")
    law_cfg = cfg.get("law_template_conditions", {}) if isinstance(cfg.get("law_template_conditions"), dict) else {}
    spike_delta = _safe_float(law_cfg.get("external_spike_delta_gt", 0.25), 0.25)
    if ext_ratio_today > (ext_ratio_7d_avg + spike_delta):
        risk_flags.append("law_template_external_spike")
    instability_latest_lt = _safe_float(rs_cfg.get("instability_latest_lt", 0.55), 0.55)
    if reasoning_stability_latest < instability_latest_lt:
        risk_flags.append("reasoning_instability")

    # Zero-Drift defrost guard (v1.3)
    zero_drift_defrost = False
    zero_drift_defrost_mode = "stable"
    zero_drift_defrost_reasons: List[str] = []
    if zero_drift_auto_count_30d >= 5 and reasoning_stability_avg_7d < 0.75:
        zero_drift_defrost = True
        zero_drift_defrost_mode = "stable"
        zero_drift_defrost_reasons.append(
            f"zero_drift_auto_count_30d={zero_drift_auto_count_30d} & reasoning_stability_avg_7d={reasoning_stability_avg_7d:.3f}<0.75"
        )
    if safe_transition_total_30d >= 3 and safe_to_safe_ratio_30d < 0.40:
        zero_drift_defrost = True
        zero_drift_defrost_mode = "stable"
        zero_drift_defrost_reasons.append(
            f"safe_to_safe_ratio_30d={safe_to_safe_ratio_30d:.3f}<0.40 (n={safe_transition_total_30d})"
        )
    if "law_template_external_spike" in risk_flags and reasoning_stability_latest < 0.60:
        zero_drift_defrost = True
        zero_drift_defrost_mode = "safe"
        zero_drift_defrost_reasons.append(
            f"law_template_external_spike & reasoning_stability_latest={reasoning_stability_latest:.3f}<0.60"
        )
    if zero_drift_defrost and "zero_drift_degraded" not in risk_flags:
        risk_flags.append("zero_drift_degraded")
    zero_drift_state = "defrost" if zero_drift_defrost else ("auto" if zero_drift_auto_count_30d > 0 else "normal")

    mode = "normal"
    reason = "normal_band"
    evolution_speed = "normal"
    evolution_speed_reason = "normal_band"
    base_rule_update_rate = 1.0
    rule_update_rate = 1.0
    rule_update_rate_reason = "normal_speed"
    rule_update_rate_factors: Dict[str, Any] = {}
    freeze = False
    targets_cfg = cfg.get("targets", {}) if isinstance(cfg.get("targets"), dict) else {}
    normal_cfg = targets_cfg.get("normal", {}) if isinstance(targets_cfg.get("normal"), dict) else {}
    boost_cfg = targets_cfg.get("boost", {}) if isinstance(targets_cfg.get("boost"), dict) else {}
    slowdown_cfg = targets_cfg.get("slowdown", {}) if isinstance(targets_cfg.get("slowdown"), dict) else {}
    freeze_cfg_targets = targets_cfg.get("freeze", {}) if isinstance(targets_cfg.get("freeze"), dict) else {}
    beta_target = _safe_float(normal_cfg.get("beta", 0.03), 0.03)
    alpha_target = current_alpha

    prev_mode = str(prev.get("mode", "normal"))
    defrost_cfg = cfg.get("defrost_conditions", {}) if isinstance(cfg.get("defrost_conditions"), dict) else {}
    defrost_ready = (
        health_green_streak >= int(defrost_cfg.get("health_green_streak_gte", 2))
        and drift_3d < _safe_float(defrost_cfg.get("drift_3d_lt", 0.18), 0.18)
    )

    if freeze_trigger:
        mode = "freeze"
        freeze = True
        reason = "freeze_guard"
        evolution_speed = "freeze"
        evolution_speed_reason = "freeze_guard"
        base_rule_update_rate = 0.0
        rule_update_rate = 0.0
        rule_update_rate_reason = "freeze_guard"
        beta_target = _safe_float(freeze_cfg_targets.get("beta", 0.0), 0.0)
        alpha_target = min(current_alpha, _safe_float(freeze_cfg_targets.get("alpha_cap", 0.03), 0.03))
    elif prev_mode == "freeze" and not defrost_ready:
        mode = "freeze"
        freeze = True
        reason = "freeze_hold"
        evolution_speed = "freeze"
        evolution_speed_reason = "freeze_hold"
        base_rule_update_rate = 0.0
        rule_update_rate = 0.0
        rule_update_rate_reason = "freeze_hold"
        beta_target = _safe_float(freeze_cfg_targets.get("beta", 0.0), 0.0)
        alpha_target = min(current_alpha, _safe_float(freeze_cfg_targets.get("alpha_cap", 0.03), 0.03))
    elif prev_mode == "freeze" and defrost_ready:
        mode = "normal"
        freeze = False
        reason = "defrost"
        evolution_speed = "normal"
        evolution_speed_reason = "defrost"
        base_rule_update_rate = 1.0
        rule_update_rate = 1.0
        rule_update_rate_reason = "defrost"
        beta_target = _safe_float(normal_cfg.get("beta", 0.03), 0.03)
    else:
        boost_cfg_cond = cfg.get("boost_conditions", {}) if isinstance(cfg.get("boost_conditions"), dict) else {}
        slowdown_cfg_cond = cfg.get("slowdown_conditions", {}) if isinstance(cfg.get("slowdown_conditions"), dict) else {}
        if "zero_drift_degraded" in risk_flags:
            mode = "slowdown"
            reason = "zero_drift_degraded"
            evolution_speed = "slowdown"
            evolution_speed_reason = "zero_drift_degraded"
            base_rule_update_rate = 0.5
            rule_update_rate = 0.5
            rule_update_rate_reason = "slowdown"
            beta_target = _safe_float(slowdown_cfg.get("beta", 0.0), 0.0)
            alpha_target = min(current_alpha, _safe_float(slowdown_cfg.get("alpha_cap", 0.03), 0.03))
        else:
            boost_cond = (
                feedback_applied_streak >= int(boost_cfg_cond.get("feedback_applied_streak_min", 3))
                and health_green_streak >= int(boost_cfg_cond.get("health_green_streak_min", 3))
                and drift_7d < _safe_float(boost_cfg_cond.get("drift_7d_lt", 0.12), 0.12)
                and delta_std_7d < _safe_float(boost_cfg_cond.get("weight_delta_std_7d_lt", 0.015), 0.015)
            )
            slowdown_cond = (
                len(warnings) > int(slowdown_cfg_cond.get("warnings_gt", 1))
                or str(slowdown_cfg_cond.get("feedback_guard_contains", "drift_guard"))
                in [str(x) for x in feedback_guards]
                or drift_7d > _safe_float(slowdown_cfg_cond.get("drift_7d_gt", 0.22), 0.22)
            )
            if boost_cond:
                mode = "boost"
                reason = "stable_boost"
                evolution_speed = "normal"
                evolution_speed_reason = "boost_allowed"
                base_rule_update_rate = 1.0
                rule_update_rate = 1.0
                rule_update_rate_reason = "normal_speed"
                beta_target = _safe_float(boost_cfg.get("beta", 0.08), 0.08)
                alpha_target = min(current_alpha + _safe_float(boost_cfg.get("alpha_step_up", 0.005), 0.005), 0.10)
            elif slowdown_cond:
                mode = "slowdown"
                reason = "risk_slowdown"
                evolution_speed = "slowdown"
                evolution_speed_reason = "risk_slowdown"
                base_rule_update_rate = 0.5
                rule_update_rate = 0.5
                rule_update_rate_reason = "slowdown"
                beta_target = _safe_float(slowdown_cfg.get("beta", 0.0), 0.0)
                alpha_target = min(current_alpha, _safe_float(slowdown_cfg.get("alpha_cap", 0.03), 0.03))

    # v1.1: variable rule update rate (except freeze path)
    law_template_external_spike = "law_template_external_spike" in risk_flags
    causal_rate_factor = 1.0
    causal_rate_reason = "neutral"
    causal_effect_score_stability = 0.0
    causal_effect_delta_drift = 0.0
    causal_effect_stability_rate = 0.0
    causal_evolution_bias = 0.0
    causal_speed_factor = 1.0
    causal_speed_reason = "neutral"
    causal_vector: Dict[str, Any] = {"score_stability": 0.0, "delta_drift": 0.0, "stability_rate": 0.0}
    if base_rule_update_rate > 0.0:
        stability_factor = 0.7 + (0.3 * reasoning_stability_avg_7d)
        drift_factor = max(0.5, 1.0 - min(0.5, drift_7d))
        spike_factor = 0.9 if law_template_external_spike else 1.0
        variable_rate = base_rule_update_rate * stability_factor * drift_factor * spike_factor
        rule_update_rate = max(0.2, min(1.0, variable_rate))
        rule_update_rate_reason = f"{rule_update_rate_reason}|variable_control"
        rule_update_rate_factors = {
            "base_rate": round(_safe_float(base_rule_update_rate, 1.0), 6),
            "stability_factor": round(_safe_float(stability_factor, 1.0), 6),
            "drift_factor": round(_safe_float(drift_factor, 1.0), 6),
            "spike_factor": round(_safe_float(spike_factor, 1.0), 6),
            "law_template_external_spike": bool(law_template_external_spike),
            "final_rate": round(_safe_float(rule_update_rate, 1.0), 6),
        }

        # v2.0: causal directionality control (lag x confidence gate)
        causal_cfg = cfg.get("causal_control", {}) if isinstance(cfg.get("causal_control"), dict) else {}
        if bool(causal_cfg.get("enabled", True)):
            conf_gate_min = _safe_float(causal_cfg.get("confidence_gate_min", 0.20), 0.20)
            confidence = max(
                0.0,
                min(
                    1.0,
                    _safe_float(causal_lag.get("causal_confidence_avg_7d", 0.2), 0.2),
                ),
            )
            lag_score_stability = _safe_float(causal_lag.get("lag_score_stability", 0.0), 0.0)
            lag_delta_drift = _safe_float(causal_lag.get("lag_delta_drift", 0.0), 0.0)
            lag_stability_rate = _safe_float(causal_lag.get("lag_stability_rate", 0.0), 0.0)

            if confidence >= conf_gate_min:
                causal_effect_score_stability = lag_score_stability * confidence
                causal_effect_delta_drift = lag_delta_drift * confidence
                causal_effect_stability_rate = lag_stability_rate * confidence
                combined = (
                    _safe_float(causal_cfg.get("w_score_stability", 0.40), 0.40) * causal_effect_score_stability
                    + _safe_float(causal_cfg.get("w_delta_drift_inverse", 0.30), 0.30) * (-causal_effect_delta_drift)
                    + _safe_float(causal_cfg.get("w_stability_rate", 0.30), 0.30) * causal_effect_stability_rate
                )
                eps = _safe_float(causal_cfg.get("epsilon", 0.04), 0.04)
                if combined > eps:
                    k1 = _safe_float(causal_cfg.get("k_positive", 0.15), 0.15)
                    causal_rate_factor = 1.0 + (k1 * combined)
                    causal_rate_reason = "causal_positive"
                elif combined < -eps:
                    k2 = _safe_float(causal_cfg.get("k_negative", 0.20), 0.20)
                    causal_rate_factor = 1.0 - (k2 * abs(combined))
                    causal_rate_reason = "causal_negative"
                else:
                    causal_rate_factor = 1.0
                    causal_rate_reason = "causal_within_epsilon"
            else:
                causal_rate_factor = 1.0
                causal_rate_reason = "causal_low_confidence_gate"

            fmin = _safe_float(causal_cfg.get("factor_min", 0.80), 0.80)
            fmax = _safe_float(causal_cfg.get("factor_max", 1.20), 1.20)
            causal_rate_factor = max(fmin, min(fmax, _safe_float(causal_rate_factor, 1.0)))
            rule_update_rate = max(0.2, min(1.0, _safe_float(rule_update_rate, 1.0) * causal_rate_factor))
            rule_update_rate_reason = f"{rule_update_rate_reason}|causal_control"
            rule_update_rate_factors["causal_rate_factor"] = round(_safe_float(causal_rate_factor, 1.0), 6)
            rule_update_rate_factors["final_rate"] = round(_safe_float(rule_update_rate, 1.0), 6)

        # v3.0: causal evolution law (balanced mode)
        cev_cfg = cfg.get("causal_evolution", {}) if isinstance(cfg.get("causal_evolution"), dict) else {}
        if bool(cev_cfg.get("enabled", True)):
            conf_gate_min = _safe_float(cev_cfg.get("confidence_gate_min", 0.20), 0.20)
            confidence = max(
                0.0,
                min(
                    1.0,
                    _safe_float(causal_lag.get("causal_confidence_avg_7d", 0.2), 0.2),
                ),
            )
            if confidence >= conf_gate_min:
                w_ss = _safe_float(cev_cfg.get("w_score_stability", 0.34), 0.34)
                w_dd = _safe_float(cev_cfg.get("w_delta_drift_inverse", 0.33), 0.33)
                w_sr = _safe_float(cev_cfg.get("w_stability_rate", 0.33), 0.33)
                causal_evolution_bias = (
                    (w_ss * _safe_float(causal_effect_score_stability, 0.0))
                    + (w_dd * (-_safe_float(causal_effect_delta_drift, 0.0)))
                    + (w_sr * _safe_float(causal_effect_stability_rate, 0.0))
                )
                k_bias = _safe_float(cev_cfg.get("k_bias", 0.15), 0.15)
                raw_factor = 1.0 + (k_bias * _safe_float(causal_evolution_bias, 0.0))
                fmin = _safe_float(cev_cfg.get("factor_min", 0.85), 0.85)
                fmax = _safe_float(cev_cfg.get("factor_max", 1.15), 1.15)
                causal_speed_factor = max(fmin, min(fmax, raw_factor))
                rule_update_rate = max(0.2, min(1.0, _safe_float(rule_update_rate, 1.0) * causal_speed_factor))
                rule_update_rate_reason = f"{rule_update_rate_reason}|causal_evolution"
                causal_speed_reason = "causal_evolution_applied"
            else:
                causal_speed_factor = 1.0
                causal_speed_reason = "causal_evolution_low_confidence_gate"
            causal_vector = {
                "score_stability": round(_safe_float(causal_effect_score_stability, 0.0), 6),
                "delta_drift": round(_safe_float(causal_effect_delta_drift, 0.0), 6),
                "stability_rate": round(_safe_float(causal_effect_stability_rate, 0.0), 6),
            }
            rule_update_rate_factors["causal_speed_factor"] = round(_safe_float(causal_speed_factor, 1.0), 6)
            rule_update_rate_factors["final_rate"] = round(_safe_float(rule_update_rate, 1.0), 6)
    else:
        rule_update_rate_factors = {
            "base_rate": 0.0,
            "stability_factor": 1.0,
            "drift_factor": 1.0,
            "spike_factor": 1.0,
            "law_template_external_spike": bool(law_template_external_spike),
            "causal_rate_factor": 1.0,
            "causal_speed_factor": 1.0,
            "final_rate": 0.0,
        }

    # v3.2: causal streak transition risk flags
    v32 = _build_v32_causal_risk_signals(
        history=history,
        current_bias=_safe_float(causal_evolution_bias, 0.0),
        current_speed=_safe_float(causal_speed_factor, 1.0),
        current_vector=causal_vector,
    )
    if bool(v32.get("causal_bias_negative_run", False)):
        risk_flags.append("causal_bias_negative_run")
    if bool(v32.get("causal_bias_flip_negative", False)):
        risk_flags.append("causal_bias_flip_negative")
    if bool(v32.get("causal_speed_drop", False)):
        risk_flags.append("causal_speed_drop")
    if bool(v32.get("causal_vector_inversion", False)):
        risk_flags.append("causal_vector_inversion")

    # v3.2.1: enforce slowdown clamp when causal flip-negative is active.
    if "causal_bias_flip_negative" in risk_flags and mode != "freeze":
        mode = "slowdown"
        reason = "causal_bias_flip_negative"
        evolution_speed = "slowdown"
        evolution_speed_reason = "causal_bias_flip_negative"
        beta_target = _safe_float(slowdown_cfg.get("beta", 0.0), 0.0)
        alpha_target = min(current_alpha, _safe_float(slowdown_cfg.get("alpha_cap", 0.03), 0.03))
        rule_update_rate = min(_safe_float(rule_update_rate, 1.0), 0.5)
        if "flip_slowdown" not in rule_update_rate_reason:
            rule_update_rate_reason = f"{rule_update_rate_reason}|flip_slowdown"
        if "final_rate" in rule_update_rate_factors:
            rule_update_rate_factors["final_rate"] = round(_safe_float(rule_update_rate, 1.0), 6)
        causal_flip_slowdown_applied = True

    # v3.3: flip-negative 7d threshold layered slowdown control.
    flip_negative_count_7d, flip_negative_ratio_7d = _flip_negative_stats_7d(
        history,
        current_flip_negative=bool(v32.get("causal_bias_flip_negative", False)),
    )
    causal_flip_slowdown_level = 0
    if flip_negative_count_7d >= 5:
        causal_flip_slowdown_level = 2
        if "causal_flip_negative_high_frequency" not in risk_flags:
            risk_flags.append("causal_flip_negative_high_frequency")
        if mode != "freeze":
            mode = "slowdown"
            reason = "causal_flip_negative_high_frequency"
            evolution_speed = "slowdown"
            evolution_speed_reason = "causal_flip_negative_high_frequency"
            beta_target = _safe_float(slowdown_cfg.get("beta", 0.0), 0.0)
            alpha_target = min(current_alpha, _safe_float(slowdown_cfg.get("alpha_cap", 0.03), 0.03))
            rule_update_rate = min(_safe_float(rule_update_rate, 1.0), 0.2)
            if "flip_threshold_lv2" not in rule_update_rate_reason:
                rule_update_rate_reason = f"{rule_update_rate_reason}|flip_threshold_lv2"
            causal_flip_slowdown_applied = True
    elif flip_negative_count_7d >= 3:
        causal_flip_slowdown_level = 1
        if mode != "freeze":
            mode = "slowdown"
            evolution_speed = "slowdown"
            if not reason:
                reason = "causal_flip_negative_moderate_frequency"
            if not evolution_speed_reason:
                evolution_speed_reason = "causal_flip_negative_moderate_frequency"
            beta_target = _safe_float(slowdown_cfg.get("beta", 0.0), 0.0)
            alpha_target = min(current_alpha, _safe_float(slowdown_cfg.get("alpha_cap", 0.03), 0.03))
            rule_update_rate = min(_safe_float(rule_update_rate, 1.0), 0.35)
            if "flip_threshold_lv1" not in rule_update_rate_reason:
                rule_update_rate_reason = f"{rule_update_rate_reason}|flip_threshold_lv1"
            causal_flip_slowdown_applied = True
    if "final_rate" in rule_update_rate_factors:
        rule_update_rate_factors["final_rate"] = round(_safe_float(rule_update_rate, 1.0), 6)
    flip_level_label = _label_flip_level(causal_flip_slowdown_level)
    evolution_speed_reason = _merge_reason_label(evolution_speed_reason, flip_level_label)

    ranges_cfg = cfg.get("ranges", {}) if isinstance(cfg.get("ranges"), dict) else {}
    alpha_min = _safe_float(ranges_cfg.get("alpha_min", 0.01), 0.01)
    alpha_max = _safe_float(ranges_cfg.get("alpha_max", 0.10), 0.10)
    beta_min = _safe_float(ranges_cfg.get("beta_min", 0.00), 0.00)
    beta_max = _safe_float(ranges_cfg.get("beta_max", 0.08), 0.08)
    alpha_target = max(alpha_min, min(alpha_max, _safe_float(alpha_target, 0.05)))
    beta_target = max(beta_min, min(beta_max, _safe_float(beta_target, 0.03)))

    decision = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "profile": profile_name,
        "mode": mode,
        "evolution_speed": evolution_speed,
        "evolution_speed_reason": evolution_speed_reason,
        "freeze": freeze,
        "reason": reason,
        "targets": {
            "alpha": round(alpha_target, 6),
            "beta": round(beta_target, 6),
            "rule_update_rate": round(_safe_float(rule_update_rate, 1.0), 6),
        },
        "current": {
            "alpha": round(current_alpha, 6),
        },
        "signals": {
            "mini_feedback_applied_streak": feedback_applied_streak,
            "mini_health_green_streak": health_green_streak,
            "mini_feedback_false_streak": feedback_false_streak,
            "scheduler_drift_7d": round(drift_7d, 6),
            "scheduler_drift_3d": round(drift_3d, 6),
            "weight_delta_std_7d": round(delta_std_7d, 6),
            "weight_delta_sum_3d": round(delta_sum_3d, 6),
            "mini_health_warnings": len(warnings),
            "mini_health_errors": len(errors),
            "feedback_guard_reasons": feedback_guards,
            "law_template_source_latest": law_template_source_latest,
            "law_template_external_ratio_today": round(ext_ratio_today, 6),
            "law_template_external_ratio_7d_avg": round(ext_ratio_7d_avg, 6),
            "law_template_external_ratio_14d_avg": round(ext_ratio_14d_avg, 6),
            "reasoning_stability_latest": round(reasoning_stability_latest, 6),
            "reasoning_stability_avg_7d": round(reasoning_stability_avg_7d, 6),
            "zero_drift_auto_count_30d": int(zero_drift_auto_count_30d),
            "safe_to_safe_ratio_30d": round(safe_to_safe_ratio_30d, 6),
            "safe_transition_total_30d": int(safe_transition_total_30d),
            "zero_drift_defrost": bool(zero_drift_defrost),
            "zero_drift_defrost_mode": str(zero_drift_defrost_mode),
            "zero_drift_defrost_reason": " | ".join(zero_drift_defrost_reasons),
            # --- Drift Forecast 予測値 ---
            "drift_forecast": drift_forecast_result,
            "rule_update_rate": round(_safe_float(rule_update_rate, 1.0), 6),
            "rule_update_rate_reason": rule_update_rate_reason,
            "rule_update_rate_factors": rule_update_rate_factors,
            "lag_score_stability": round(_safe_float(causal_lag.get("lag_score_stability", 0.0), 0.0), 6),
            "lag_delta_drift": round(_safe_float(causal_lag.get("lag_delta_drift", 0.0), 0.0), 6),
            "lag_stability_rate": round(_safe_float(causal_lag.get("lag_stability_rate", 0.0), 0.0), 6),
            "causal_confidence_latest": round(_safe_float(causal_lag.get("causal_confidence_latest", 0.2), 0.2), 6),
            "causal_confidence_avg_7d": round(_safe_float(causal_lag.get("causal_confidence_avg_7d", 0.2), 0.2), 6),
            "causal_effect_score_stability": round(_safe_float(causal_effect_score_stability, 0.0), 6),
            "causal_effect_delta_drift": round(_safe_float(causal_effect_delta_drift, 0.0), 6),
            "causal_effect_stability_rate": round(_safe_float(causal_effect_stability_rate, 0.0), 6),
            "causal_rate_factor": round(_safe_float(causal_rate_factor, 1.0), 6),
            "causal_rate_reason": causal_rate_reason,
            "causal_vector": causal_vector,
            "causal_evolution_bias": round(_safe_float(causal_evolution_bias, 0.0), 6),
            "causal_speed_factor": round(_safe_float(causal_speed_factor, 1.0), 6),
            "causal_speed_reason": causal_speed_reason,
            "causal_bias_run_length": _safe_int(v32.get("causal_bias_run_length", 0), 0),
            "causal_bias_flip": str(v32.get("causal_bias_flip", "none")),
            "flip_negative_count_7d": _safe_int(flip_negative_count_7d, 0),
            "flip_negative_ratio_7d": round(_safe_float(flip_negative_ratio_7d, 0.0), 6),
            "causal_flip_slowdown_level": _safe_int(causal_flip_slowdown_level, 0),
            "evolution_speed_reason_flip_level": flip_level_label,
            "causal_speed_drop_streak": _safe_int(v32.get("causal_speed_drop_streak", 0), 0),
            "causal_vector_inversion_count": _safe_int(v32.get("causal_vector_inversion_count", 0), 0),
            "causal_flip_slowdown_applied": bool(causal_flip_slowdown_applied),
        },
        "trend": {
            "law_dependency": law_dependency,
            "reasoning_stability": reasoning_stability,
            "zero_drift_state": zero_drift_state,
        },
        "risk_flags": risk_flags,
        "config_source": str(user_config_path),
        "profile_source": str((profile_dir or DEFAULT_PROFILE_DIR) / f"{profile_name}.json"),
    }

    out = output_json or DEFAULT_OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(decision, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    log_row = {
        "timestamp": decision.get("timestamp"),
        "profile": profile_name,
        "mode": mode,
        "evolution_speed": evolution_speed,
        "reasoning_stability": reasoning_stability,
        "reasoning_stability_latest": round(_safe_float(reasoning_stability_latest, 0.0), 6),
        "scheduler_drift_7d": round(_safe_float(drift_7d, 0.0), 6),
        "rule_update_rate": round(_safe_float(rule_update_rate, 1.0), 6),
        "causal_vector": decision.get("signals", {}).get("causal_vector", {}),
        "causal_evolution_bias": round(_safe_float(causal_evolution_bias, 0.0), 6),
        "causal_speed_factor": round(_safe_float(causal_speed_factor, 1.0), 6),
        "causal_speed_reason": str(causal_speed_reason),
        "causal_confidence_avg_7d": round(_safe_float(causal_lag.get("causal_confidence_avg_7d", 0.2), 0.2), 6),
    }
    _append_jsonl(causal_evolution_log_jsonl or DEFAULT_CAUSAL_EVOLUTION_LOG_PATH, log_row)
    return decision


def main() -> None:
    p = argparse.ArgumentParser(description="Evaluate Scheduler evolution control decision (v2.0).")
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_PATH))
    p.add_argument("--mini-trace-health-json", default=str(DEFAULT_MINI_TRACE_HEALTH_PATH))
    p.add_argument("--mini-feedback-json", default=str(DEFAULT_MINI_FEEDBACK_PATH))
    p.add_argument("--weights-state-json", default=str(DEFAULT_WEIGHTS_STATE_PATH))
    p.add_argument("--prev-decision-json", default=str(DEFAULT_PREV_DECISION_PATH))
    p.add_argument("--config-json", default=str(DEFAULT_CONFIG_PATH))
    p.add_argument("--profile", default="balanced", choices=["safe", "balanced", "aggressive"])
    p.add_argument("--profile-dir", default=str(DEFAULT_PROFILE_DIR))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--causal-evolution-log-jsonl", default=str(DEFAULT_CAUSAL_EVOLUTION_LOG_PATH))
    args = p.parse_args()
    result = evaluate_evolution_control(
        history_jsonl=Path(args.history_jsonl),
        mini_trace_health_json=Path(args.mini_trace_health_json),
        mini_feedback_json=Path(args.mini_feedback_json),
        weights_state_json=Path(args.weights_state_json),
        prev_decision_json=Path(args.prev_decision_json),
        config_json=Path(args.config_json),
        profile=str(args.profile),
        profile_dir=Path(args.profile_dir),
        output_json=Path(args.output_json),
        causal_evolution_log_jsonl=Path(args.causal_evolution_log_jsonl),
    )
    print(f"evolution_mode={result.get('mode', 'normal')}")
    print(f"evolution_control={args.output_json}")


if __name__ == "__main__":
    main()
