from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


DEFAULT_MINI_TRACE_PATH = Path("no_stall/scheduler/mini_decision_trace.jsonl")
DEFAULT_MINI_TRACE_HEALTH_PATH = Path("no_stall/scheduler/mini_trace_health.json")
DEFAULT_STATUS_PATH = Path("no_stall/scheduler/scheduler_status.json")
DEFAULT_HISTORY_PATH = Path("no_stall/scheduler/scheduler_history.jsonl")
DEFAULT_WEIGHTS_STATE_PATH = Path("no_stall/scheduler/scheduler_weights.json")
DEFAULT_OUTPUT_PATH = Path("no_stall/scheduler/mini_feedback_report.json")

DEFAULT_WEIGHTS = {
    "drift_variance": 0.42,
    "match_rate": 0.18,
    "role_ratio_diff": 0.12,
    "revision_recent": 0.16,
    "failure_count_recent": 0.12,
}

MIN_WEIGHT = 0.05
MAX_WEIGHT = 0.60
FEEDBACK_MIN_BETA = 0.00
FEEDBACK_MAX_BETA = 0.05
FEEDBACK_DEFAULT_BETA = 0.03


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


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    total = sum(max(0.0, _safe_float(v, 0.0)) for v in weights.values())
    if total <= 0.0:
        n = len(weights)
        return {k: (1.0 / n if n else 0.0) for k in weights.keys()}
    return {k: max(0.0, _safe_float(v, 0.0)) / total for k, v in weights.items()}


def _clamp_weight(v: float) -> float:
    return max(MIN_WEIGHT, min(MAX_WEIGHT, _safe_float(v, MIN_WEIGHT)))


def _load_weights_state(weights_state_json: Path) -> Tuple[Dict[str, float], float]:
    state = _read_json(weights_state_json)
    src = state.get("weights", {}) if isinstance(state.get("weights"), dict) else {}
    weights = {k: _clamp_weight(_safe_float(src.get(k, DEFAULT_WEIGHTS[k]), DEFAULT_WEIGHTS[k])) for k in DEFAULT_WEIGHTS}
    weights = _normalize_weights(weights)
    alpha = _safe_float(state.get("alpha", 0.05), 0.05)
    return weights, alpha


def _save_weights_state(
    weights_state_json: Path,
    weights: Dict[str, float],
    alpha: float,
    *,
    note: str,
) -> None:
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "weights": {k: round(_safe_float(v, 0.0), 6) for k, v in weights.items()},
        "alpha": round(_safe_float(alpha, 0.05), 6),
        "last_update": datetime.now(timezone.utc).date().isoformat(),
        "note": note,
    }
    _write_json(weights_state_json, payload)


def _std(vals: List[float]) -> float:
    if not vals:
        return 0.0
    m = sum(vals) / len(vals)
    var = sum((v - m) ** 2 for v in vals) / len(vals)
    return var ** 0.5


def _collect_law_template_sources(obj: Any) -> List[str]:
    out: List[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k) == "law_template_source":
                s = str(v).strip().lower()
                if s:
                    out.append(s)
            else:
                out.extend(_collect_law_template_sources(v))
    elif isinstance(obj, list):
        for x in obj:
            out.extend(_collect_law_template_sources(x))
    return out


def _collect_sensor_stability_scores(obj: Any) -> List[float]:
    out: List[float] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k) == "sensor_stability_score":
                out.append(_safe_float(v, -1.0))
            else:
                out.extend(_collect_sensor_stability_scores(v))
    elif isinstance(obj, list):
        for x in obj:
            out.extend(_collect_sensor_stability_scores(x))
    return out


def _law_template_source_summary(mini_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    sources: List[str] = []
    for row in mini_rows:
        if isinstance(row, dict):
            sources.extend(_collect_law_template_sources(row))
    counts: Dict[str, int] = {}
    for s in sources:
        counts[s] = counts.get(s, 0) + 1
    total = sum(counts.values())
    latest = sources[-1] if sources else "internal"
    external_ratio = (counts.get("external", 0) / total) if total > 0 else 0.0
    return {
        "latest_source": latest,
        "counts": counts,
        "external_ratio": round(external_ratio, 6),
        "total_observed": total,
    }


def _sensor_stability_summary(
    mini_rows: List[Dict[str, Any]], history_rows: List[Dict[str, Any]]
) -> Dict[str, Any]:
    values: List[float] = []
    for row in mini_rows:
        if not isinstance(row, dict):
            continue
        values.extend(_collect_sensor_stability_scores(row))
    values = [v for v in values if 0.0 <= _safe_float(v, -1.0) <= 1.0]
    if not values:
        hist = history_rows[-7:]
        for row in hist:
            if not isinstance(row, dict):
                continue
            v = _safe_float(row.get("decision_trace_sensor_stability_score", -1.0), -1.0)
            if 0.0 <= v <= 1.0:
                values.append(v)
    if not values:
        return {"latest": 0.0, "avg_7d": 0.0, "min": 0.0, "max": 0.0, "count": 0}
    recent = values[-7:]
    return {
        "latest": round(values[-1], 6),
        "avg_7d": round(sum(recent) / len(recent), 6),
        "min": round(min(values), 6),
        "max": round(max(values), 6),
        "count": len(values),
    }


def _scheduler_drift_7d(history_rows: List[Dict[str, Any]]) -> float:
    recent = history_rows[-7:]
    vals = [_safe_float(r.get("decision_trace_drift_sensor", 0.0), 0.0) for r in recent if isinstance(r, dict)]
    return (sum(vals) / len(vals)) if vals else 0.0


def _mini_success_components(mini_rows: List[Dict[str, Any]]) -> Dict[str, float]:
    good = []
    for row in mini_rows[-200:]:
        if not isinstance(row, dict):
            continue
        score = _safe_float(row.get("scheduler_policy_score", 0.0), 0.0)
        bonus = _safe_float(row.get("scheduler_policy_bonus", 0.0), 0.0)
        sel = _safe_float(row.get("selector_score", 0.0), 0.0)
        # 成功寄り判定（緩め）
        if (not bool(row.get("retire", False))) and (score >= 0.55) and (sel >= 0.50) and (bonus >= -0.02):
            good.append(row)

    if not good:
        return {}

    # scheduler_policy_trace.features を利用
    def _avg_feature(key: str) -> float:
        vals = []
        for g in good:
            tr = g.get("scheduler_policy_trace", {})
            ft = tr.get("features", {}) if isinstance(tr, dict) else {}
            if isinstance(ft, dict):
                vals.append(_safe_float(ft.get(key, 0.0), 0.0))
        return (sum(vals) / len(vals)) if vals else 0.0

    f_drift = _avg_feature("drift_rate")
    f_match = _avg_feature("match_rate")
    f_role = _avg_feature("role_ratio_diff")
    f_revision = _avg_feature("revision_recent")
    f_failure = _avg_feature("failure_recent")

    # 学習方向（大きいほど重みを増やしたい）
    raw = {
        "drift_variance": 1.0 - f_drift,
        "match_rate": f_match,
        "role_ratio_diff": 1.0 - f_role,
        "revision_recent": 1.0 - f_revision,
        "failure_count_recent": 1.0 - f_failure,
    }
    raw = {k: max(0.0, _safe_float(v, 0.0)) for k, v in raw.items()}
    return _normalize_weights(raw)


def apply_mini_feedback(
    *,
    mini_trace_jsonl: Path | None = None,
    mini_trace_health_json: Path | None = None,
    status_json: Path | None = None,
    history_jsonl: Path | None = None,
    weights_state_json: Path | None = None,
    output_json: Path | None = None,
    beta: float = FEEDBACK_DEFAULT_BETA,
) -> Dict[str, Any]:
    mini_trace_path = mini_trace_jsonl or DEFAULT_MINI_TRACE_PATH
    health_path = mini_trace_health_json or DEFAULT_MINI_TRACE_HEALTH_PATH
    status_path = status_json or DEFAULT_STATUS_PATH
    history_path = history_jsonl or DEFAULT_HISTORY_PATH
    weights_path = weights_state_json or DEFAULT_WEIGHTS_STATE_PATH
    out_path = output_json or DEFAULT_OUTPUT_PATH

    mini_rows = _read_jsonl(mini_trace_path)
    health = _read_json(health_path)
    status = _read_json(status_path)
    history_rows = _read_jsonl(history_path)
    old_weights, alpha = _load_weights_state(weights_path)

    mini_recent = mini_rows[-200:]
    mini_scores = [_safe_float(r.get("scheduler_policy_score", 0.0), 0.0) for r in mini_recent if isinstance(r, dict)]
    avg_policy_score_7d = (sum(mini_scores) / len(mini_scores)) if mini_scores else 0.0
    policy_score_std_7d = _std(mini_scores)
    drift_7d = _scheduler_drift_7d(history_rows)
    recent_failures = _safe_int((status.get("summary") or {}).get("failed", 0), 0)

    health_ok = bool(health.get("ok", False))
    health_warnings = health.get("warnings", [])
    health_errors = health.get("errors", [])
    is_green = health_ok and isinstance(health_warnings, list) and len(health_warnings) == 0 and isinstance(health_errors, list) and len(health_errors) == 0

    guard_reasons: List[str] = []
    if not is_green:
        guard_reasons.append("health_not_green")
    if avg_policy_score_7d <= 0.55:
        guard_reasons.append("avg_policy_score_low")
    if policy_score_std_7d >= 0.12:
        guard_reasons.append("policy_score_std_high")
    if drift_7d >= 0.15:
        guard_reasons.append("drift_guard")
    if recent_failures > 0:
        guard_reasons.append("recent_failures_guard")

    mini_comp = _mini_success_components(mini_recent)
    source_summary = _law_template_source_summary(mini_recent)
    sensor_stability = _sensor_stability_summary(mini_recent, history_rows)
    beta_clamped = max(FEEDBACK_MIN_BETA, min(FEEDBACK_MAX_BETA, _safe_float(beta, FEEDBACK_DEFAULT_BETA)))
    if beta_clamped <= 0.0:
        guard_reasons.append("beta_disabled")
    applied = len(guard_reasons) == 0 and bool(mini_comp) and beta_clamped > 0.0

    new_weights = dict(old_weights)
    if applied:
        fused: Dict[str, float] = {}
        for k, old_v in old_weights.items():
            t = _safe_float(mini_comp.get(k, old_v), old_v)
            fused[k] = (1.0 - beta_clamped) * old_v + beta_clamped * t
            fused[k] = _clamp_weight(fused[k])
        new_weights = _normalize_weights(fused)
        _save_weights_state(
            weights_path,
            new_weights,
            alpha,
            note=f"mini_feedback_applied(beta={beta_clamped:.3f})",
        )

    weight_delta = {k: round(_safe_float(new_weights.get(k, 0.0), 0.0) - _safe_float(old_weights.get(k, 0.0), 0.0), 6) for k in old_weights}
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "applied": applied,
        "beta": round(beta_clamped if applied else 0.0, 6),
        "guard_reasons": guard_reasons,
        "inputs": {
            "health_green": is_green,
            "avg_policy_score_7d": round(avg_policy_score_7d, 6),
            "policy_score_std_7d": round(policy_score_std_7d, 6),
            "scheduler_drift_7d": round(drift_7d, 6),
            "recent_failures": recent_failures,
        },
        "mini_success_components": {k: round(_safe_float(v, 0.0), 6) for k, v in mini_comp.items()},
        "law_template_source_summary": source_summary,
        "sensor_stability": sensor_stability,
        "weight_update": {
            "old": {k: round(_safe_float(v, 0.0), 6) for k, v in old_weights.items()},
            "new": {k: round(_safe_float(v, 0.0), 6) for k, v in new_weights.items()},
            "delta": weight_delta,
        },
    }
    _write_json(out_path, payload)
    return payload


def main() -> None:
    p = argparse.ArgumentParser(description="Apply v1.9 mini->scheduler feedback with safety guards.")
    p.add_argument("--mini-trace-jsonl", default=str(DEFAULT_MINI_TRACE_PATH))
    p.add_argument("--mini-trace-health-json", default=str(DEFAULT_MINI_TRACE_HEALTH_PATH))
    p.add_argument("--status-json", default=str(DEFAULT_STATUS_PATH))
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_PATH))
    p.add_argument("--weights-state-json", default=str(DEFAULT_WEIGHTS_STATE_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    p.add_argument("--beta", type=float, default=FEEDBACK_DEFAULT_BETA)
    args = p.parse_args()
    payload = apply_mini_feedback(
        mini_trace_jsonl=Path(args.mini_trace_jsonl),
        mini_trace_health_json=Path(args.mini_trace_health_json),
        status_json=Path(args.status_json),
        history_jsonl=Path(args.history_jsonl),
        weights_state_json=Path(args.weights_state_json),
        output_json=Path(args.output_json),
        beta=args.beta,
    )
    print(f"mini_feedback_applied={str(payload.get('applied', False)).lower()}")
    print(f"mini_feedback_report={args.output_json}")


if __name__ == "__main__":
    main()
