from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from ..reasoning_log_mini.log_core import LOG_DIR
except ImportError:
    from no_stall.minis.reasoning_log_mini.log_core import LOG_DIR


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _date_list(date: Optional[str], days: int) -> List[str]:
    if date:
        anchor = datetime.strptime(date, "%Y-%m-%d")
    else:
        anchor = datetime.now()
    return [(anchor - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(max(1, days))]


def _read_records_for_dates(dates: List[str]) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for day in dates:
        fpath = Path(LOG_DIR) / f"{day}.jsonl"
        if not fpath.exists():
            continue
        for line in fpath.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                if rec.get("mini") == "MiniReasonerCore" and rec.get("task") == "reasoner_run":
                    records.append(rec)
            except json.JSONDecodeError:
                continue
    records.sort(key=lambda r: r.get("timestamp", ""))
    return records


def _group_runs(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    grouped: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(dict)
    fallback_id = 0
    for rec in records:
        ctx = rec.get("context", {}) if isinstance(rec.get("context"), dict) else {}
        stage = str(ctx.get("run_stage", "unknown"))
        run_id = ctx.get("run_id")
        if not run_id:
            fallback_id += 1
            run_id = f"legacy_{fallback_id}"
        grouped[str(run_id)][stage] = rec
    return grouped


def _extract_rule_hits(record: Dict[str, Any]) -> List[str]:
    input_data = record.get("input", {})
    if not isinstance(input_data, dict):
        return []
    audit_note = input_data.get("audit_note", {})
    if not isinstance(audit_note, dict):
        return []
    hits = audit_note.get("rule_hits", [])
    if not isinstance(hits, list):
        return []
    return [str(h) for h in hits]


def generate_daily_report(date: Optional[str] = None, days: int = 1) -> Dict[str, Any]:
    dates = _date_list(date=date, days=days)
    records = _read_records_for_dates(dates)
    runs = _group_runs(records)

    policy_count = Counter()
    policy_success = Counter()
    policy_source_count = Counter()
    policy_source_success = Counter()
    reason_for_policy = Counter()
    retry_distribution = Counter()

    before_scores: List[float] = []
    after_scores: List[float] = []
    drift_deltas: List[float] = []
    after_scores_by_source: Dict[str, List[float]] = defaultdict(list)

    improved_runs = 0
    retry_triggered_runs = 0

    for run_id, stages in runs.items():
        initial = stages.get("initial")
        retry = stages.get("self_audit_retry")
        final = retry if retry is not None else initial
        if not final:
            continue

        retries = 1 if retry is not None else 0
        retry_distribution[retries] += 1
        if retries > 0:
            retry_triggered_runs += 1

        final_ctx = final.get("context", {}) if isinstance(final.get("context"), dict) else {}
        policy = str(final_ctx.get("policy_mode_requested") or "unknown")
        policy_count[policy] += 1
        policy_source = str(final_ctx.get("policy_source") or "unknown")
        policy_source_count[policy_source] += 1

        final_judgement = str(final.get("judgement", "unknown"))
        if final_judgement == "success":
            policy_success[policy] += 1
            policy_source_success[policy_source] += 1

        final_score = _safe_float((final.get("scores") or {}).get("core_score"), default=-1.0)
        if final_score >= 0:
            after_scores.append(final_score)
            after_scores_by_source[policy_source].append(final_score)

        if initial:
            initial_score = _safe_float((initial.get("scores") or {}).get("core_score"), default=-1.0)
            if initial_score >= 0:
                before_scores.append(initial_score)

            initial_drift = _safe_float((initial.get("scores") or {}).get("drift"), default=-1.0)
            final_drift = _safe_float((final.get("scores") or {}).get("drift"), default=-1.0)
            if initial_drift >= 0 and final_drift >= 0:
                drift_deltas.append(initial_drift - final_drift)

            initial_judgement = str(initial.get("judgement", "unknown"))
            if initial_judgement in {"retry", "failure"} and final_judgement == "success":
                improved_runs += 1

        for hit in _extract_rule_hits(final):
            reason_for_policy[hit] += 1

    total_runs = sum(retry_distribution.values())
    fallback_runs = sum(1 for run_id in runs if str(run_id).startswith("legacy_"))
    failure_or_retry_initial = sum(
        1
        for stages in runs.values()
        if str((stages.get("initial") or {}).get("judgement", "unknown")) in {"retry", "failure"}
    )

    policy_success_rate = {
        policy: round(policy_success[policy] / count, 4) if count else 0.0
        for policy, count in policy_count.items()
    }
    policy_source_success_rate = {
        source: round(policy_source_success[source] / count, 4) if count else 0.0
        for source, count in policy_source_count.items()
    }
    average_core_score_after_by_source = {
        source: round(sum(vals) / len(vals), 4) if vals else None
        for source, vals in after_scores_by_source.items()
    }

    return {
        "status": "ok",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "period": {"dates": dates, "days": max(1, days)},
        "total_runs": total_runs,
        "retry_triggered_runs": retry_triggered_runs,
        "fallback_grouped_runs": fallback_runs,
        "policy_mode_requested_count": dict(policy_count),
        "policy_success_rate": policy_success_rate,
        "policy_source_count": dict(policy_source_count),
        "policy_source_success_rate": policy_source_success_rate,
        "average_core_score_before": round(sum(before_scores) / len(before_scores), 4) if before_scores else None,
        "average_core_score_after": round(sum(after_scores) / len(after_scores), 4) if after_scores else None,
        "average_core_score_after_by_source": average_core_score_after_by_source,
        "failure_to_success_rate": round(improved_runs / failure_or_retry_initial, 4) if failure_or_retry_initial else 0.0,
        "retry_count_distribution": {str(k): int(v) for k, v in retry_distribution.items()},
        "drift_reduction_avg": round(sum(drift_deltas) / len(drift_deltas), 4) if drift_deltas else None,
        "reason_for_policy": dict(reason_for_policy),
    }
