"""Extract Rule Candidate v1 from MiniReasoner logs."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from no_stall.minis.reasoning_log_mini.log_core import LOG_DIR as REASONER_LOG_DIR
except ImportError:
    from no_stall_ai.no_stall.minis.reasoning_log_mini.log_core import LOG_DIR as REASONER_LOG_DIR


LOG_BASE_DIR = Path(REASONER_LOG_DIR)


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


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _read_json(path: Optional[Path]) -> Dict[str, Any]:
    if path is None or not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _load_previous_weights(path: Optional[Path]) -> Dict[str, float]:
    payload = _read_json(path)
    rules = payload.get("rules", [])
    if not isinstance(rules, list):
        return {}
    out: Dict[str, float] = {}
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        name = str(rule.get("name") or "").strip()
        if not name:
            continue
        weight = _safe_float(rule.get("weight_next"), _safe_float(rule.get("weight"), 1.0))
        out[name] = _clip(weight, 0.5, 3.0)
    return out


def _load_rule_source_success(path: Optional[Path]) -> float:
    payload = _read_json(path)
    report = payload.get("report", payload) if isinstance(payload, dict) else {}
    source = report.get("policy_source_success_rate", {})
    if isinstance(source, dict):
        return _clip(_safe_float(source.get("rule_candidate_v1"), 0.5), 0.0, 1.0)
    return 0.5


def _date_list(date: Optional[str], days: int) -> List[str]:
    if date:
        anchor = datetime.strptime(date, "%Y-%m-%d")
    else:
        anchor = datetime.now()
    return [(anchor - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(max(1, days))]


def _read_reasoner_logs(days: int = 1, date: Optional[str] = None) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for day in _date_list(date=date, days=days):
        path = Path(LOG_BASE_DIR) / f"{day}.jsonl"
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("mini") == "MiniReasonerCore" and rec.get("task") == "reasoner_run":
                records.append(rec)
    records.sort(key=lambda r: r.get("timestamp", ""))
    return records


def _group_by_run_id(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    grouped: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(dict)
    fallback = 0
    for rec in records:
        ctx = rec.get("context", {}) if isinstance(rec.get("context"), dict) else {}
        stage = str(ctx.get("run_stage", "unknown"))
        run_id = ctx.get("run_id")
        if not run_id:
            fallback += 1
            run_id = f"legacy_{fallback}"
        grouped[str(run_id)][stage] = rec
    return grouped


def _extract_retry_info(retry_rec: Dict[str, Any]) -> Tuple[str, List[str]]:
    input_data = retry_rec.get("input", {}) if isinstance(retry_rec.get("input"), dict) else {}
    audit_note = input_data.get("audit_note", {}) if isinstance(input_data.get("audit_note"), dict) else {}
    recommended_policy = str(audit_note.get("recommended_policy") or "unknown")
    rule_hits = audit_note.get("rule_hits", [])
    if not isinstance(rule_hits, list):
        rule_hits = []
    rule_hits = [str(hit) for hit in rule_hits if str(hit).strip()]
    if not rule_hits:
        rule_hits = ["unknown_trigger"]
    return recommended_policy, rule_hits


def build_rule_candidates(
    days: int = 1,
    date: Optional[str] = None,
    min_sample: int = 2,
    previous_rule_path: Optional[Path] = None,
    reasoner_daily_report_path: Optional[Path] = None,
) -> Dict[str, Any]:
    records = _read_reasoner_logs(days=days, date=date)
    grouped = _group_by_run_id(records)
    previous_weights = _load_previous_weights(previous_rule_path)
    source_success = _load_rule_source_success(reasoner_daily_report_path)

    improved_events: List[Dict[str, Any]] = []
    condition_totals = Counter()
    failure_to_success_samples = []

    for run_id, stages in grouped.items():
        initial = stages.get("initial")
        retry = stages.get("self_audit_retry")
        if not initial or not retry:
            continue

        initial_judgement = str(initial.get("judgement", "unknown"))
        retry_judgement = str(retry.get("judgement", "unknown"))

        recommended_policy, rule_hits = _extract_retry_info(retry)
        for hit in rule_hits:
            condition_totals[(hit, recommended_policy)] += 1

        if initial_judgement not in {"failure", "retry"} or retry_judgement != "success":
            continue

        initial_scores = initial.get("scores", {}) if isinstance(initial.get("scores"), dict) else {}
        retry_scores = retry.get("scores", {}) if isinstance(retry.get("scores"), dict) else {}
        initial_policy = str((initial.get("context", {}) or {}).get("policy_mode_requested", "unknown"))
        improved_score = _safe_float(retry_scores.get("core_score")) - _safe_float(initial_scores.get("core_score"))
        drift_reduction = _safe_float(initial_scores.get("drift")) - _safe_float(retry_scores.get("drift"))

        sample = {
            "run_id": run_id,
            "initial_policy": initial_policy,
            "recommended_policy": recommended_policy,
            "rule_hits": rule_hits,
            "improved_score": round(improved_score, 4),
            "drift_reduction": round(drift_reduction, 4),
        }
        failure_to_success_samples.append(sample)
        for hit in rule_hits:
            improved_events.append(
                {
                    "rule_hit": hit,
                    "policy": recommended_policy,
                    "improved_score": improved_score,
                    "drift_reduction": drift_reduction,
                }
            )

    improved_total = len(failure_to_success_samples)
    grouped_rules: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for ev in improved_events:
        grouped_rules[(ev["rule_hit"], ev["policy"])].append(ev)

    rules: List[Dict[str, Any]] = []
    for (rule_hit, policy), events in grouped_rules.items():
        sample_size = len(events)
        if sample_size < min_sample:
            continue
        support = sample_size / max(1, improved_total)
        confidence = sample_size / max(1, condition_totals[(rule_hit, policy)])
        impact_core = sum(e["improved_score"] for e in events) / sample_size
        impact_drift = sum(e["drift_reduction"] for e in events) / sample_size
        lift = confidence / max(0.0001, support)
        name = f"{rule_hit}_{policy}_rule".replace("-", "_")
        weight = previous_weights.get(name, 1.0)
        growth = 1.0 + max(0.0, impact_core) * 0.5 + (source_success - 0.5) * 0.4
        weight_next = _clip(weight * growth, 0.5, 3.0)
        policy_score = _safe_float(confidence, 0.0) * max(0.0001, max(0.0, impact_core)) * weight_next
        rules.append(
            {
                "name": name,
                "condition": {"rule_hit": rule_hit},
                "recommended_policy": policy,
                "support": round(support, 4),
                "confidence": round(confidence, 4),
                "lift": round(lift, 4),
                "impact_core_score": round(impact_core, 4),
                "impact_drift_reduction": round(impact_drift, 4),
                "weight": round(weight, 4),
                "weight_next": round(weight_next, 4),
                "policy_score": round(policy_score, 6),
                "sample_size": sample_size,
            }
        )

    rules.sort(
        key=lambda r: (_safe_float(r.get("policy_score"), 0.0), r["confidence"], r["sample_size"]),
        reverse=True,
    )

    return {
        "generated_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "period_days": max(1, days),
        "total_reasoner_records": len(records),
        "total_runs_with_retry": sum(1 for s in grouped.values() if "self_audit_retry" in s),
        "total_failure_to_success": improved_total,
        "rule_source_success_rate": round(source_success, 4),
        "weight_clip": {"min": 0.5, "max": 3.0},
        "rule_count": len(rules),
        "rules": rules,
        "failure_to_success_samples": failure_to_success_samples,
    }
