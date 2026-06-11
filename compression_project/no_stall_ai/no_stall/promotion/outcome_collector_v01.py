"""
outcome_collector_v01.py
Phase 5 - Stage 7: Real Outcome Collector.

Stages 1-6 form the Promotion Engine; the remaining gap was that Stage 5 ran on
*synthetic* outcomes. Stage 7 fills it: it turns real operational logs into the
PostPromotionOutcome records Stage 5 already consumes. With this the loop can run
on NoStall's own data instead of hand-made fixtures:

    decision -> soft_gate -> audit log -> [Stage 7 collect] -> Stage 5 -> Stage 6

Responsibility boundary (strict): Stage 7 only COLLECTS / NORMALIZES. It makes no
stability judgment and no lifecycle update - those stay in Stage 5/6. Mixing them
here would entangle responsibilities. So this module:

    soft_gate audit record / decision_output / experience_db row
        -> PostPromotionOutcome (Stage 5's type, returned directly)

Result classification is deterministic:
    failure    : rejection / validator or execution failure / unknown action
    regression : observed degradation signals (latency_regression, retry_excess,
                 fallback_loop) or explicit result=regression
    warning    : warn_high (HOLD) / concentration signals / explicit warning
    success    : warn or allow, no enforcement, no adverse signal

Note the deliberate distinction: a required-action "monitor retry/backoff latency"
is a *watch* signal and keeps result=success; only an *observed* latency
regression signal maps to result=regression.

Run as a script:
    python no_stall/promotion/outcome_collector_v01.py \
        --audit-log no_stall/soft_gate/audit/decision_output_audit.jsonl \
        --out reports/outcome_collector_v01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.stability_monitor_v01 import PostPromotionOutcome


# ============================================================================
# 1. CLASSIFICATION VOCABULARY (deterministic)
# ============================================================================

DECISION_TO_ACTION = {"GO": "allow", "WATCH": "warn", "HOLD": "warn_high"}
KNOWN_ACTIONS = frozenset({"allow", "warn", "warn_high"})

FAILURE_SIGNALS = frozenset({
    "execution_failed", "validator_failed", "adapter_schema_invalid", "critical_error",
})
REGRESSION_SIGNALS = frozenset({
    "latency_regression", "retry_excess", "retry_increase", "fallback_loop",
})
WARNING_SIGNALS = frozenset({
    "environment_single_source", "participant_single_source",
})

LATENCY_ACTION_KEYWORDS = ("latency", "retry", "backoff")


# ============================================================================
# 2. FIELD ACCESS (handles thin audit rows and decision_output-wrapped rows)
# ============================================================================


def _field(record: Dict[str, Any], key: str, default: Any = None) -> Any:
    if key in record:
        return record[key]
    dout = record.get("decision_output")
    if isinstance(dout, dict) and key in dout:
        return dout[key]
    return default


def _monitoring(record: Dict[str, Any]) -> Dict[str, Any]:
    mon = _field(record, "monitoring", {})
    return mon if isinstance(mon, dict) else {}


def _action(record: Dict[str, Any]) -> Optional[str]:
    action = _field(record, "action")
    if action:
        return action
    decision = _field(record, "decision")
    return DECISION_TO_ACTION.get(decision) if decision else None


def _action_text(record: Dict[str, Any]) -> str:
    parts: List[str] = []
    for key in ("next_actions", "required_actions"):
        items = _field(record, key, []) or []
        for it in items:
            if isinstance(it, dict):
                parts.append(str(it.get("description", "")))
            else:
                parts.append(str(it))
    return " ".join(parts).lower()


# ============================================================================
# 3. SIGNAL EXTRACTION
# ============================================================================


def _extract_signals(
    record: Dict[str, Any], action: Optional[str], enforcement: bool
) -> List[str]:
    signals: List[str] = []

    if action == "warn":
        signals.append("soft_gate_warn_only")
    if enforcement is False:
        signals.append("non_interference_preserved")

    gate_results = _field(record, "gate_results", {}) or {}
    if isinstance(gate_results, dict):
        for key, value in gate_results.items():
            if value == "WATCH":
                signals.append(f"watch_{key}")
            elif value == "HOLD":
                signals.append(f"hold_{key}")

    action_text = _action_text(record)
    if any(k in action_text for k in LATENCY_ACTION_KEYWORDS):
        signals.append("monitor_retry_backoff_latency")

    # Carry through any raw observed signals (danger / domain).
    for s in record.get("signals", []) or []:
        signals.append(str(s))

    # Dedupe, preserve order.
    seen: set[str] = set()
    ordered: List[str] = []
    for s in signals:
        if s not in seen:
            seen.add(s)
            ordered.append(s)
    return ordered


# ============================================================================
# 4. RESULT CLASSIFICATION
# ============================================================================


def _classify_result(
    record: Dict[str, Any], action: Optional[str], signals: Sequence[str]
) -> str:
    sigset = set(signals)

    is_failure = (
        record.get("status") == "REJECTED"
        or bool(record.get("error"))
        or record.get("success") is False
        or action not in KNOWN_ACTIONS
        or bool(sigset & FAILURE_SIGNALS)
    )
    if is_failure:
        return "failure"

    if record.get("result") == "regression" or (sigset & REGRESSION_SIGNALS):
        return "regression"

    if (
        action == "warn_high"
        or record.get("result") == "warning"
        or (sigset & WARNING_SIGNALS)
    ):
        return "warning"

    return "success"


# ============================================================================
# 5. IDENTITY RESOLUTION (arg overrides + filtering)
# ============================================================================


def _resolve_cluster(record: Dict[str, Any], cluster_id: Optional[str]) -> Optional[str]:
    mon = _monitoring(record)
    rec_cluster = (
        mon.get("source_cluster")
        or record.get("cluster_id")
        or _field(record, "cluster_id")
    )
    return rec_cluster or cluster_id


def _resolve_decision_id(
    record: Dict[str, Any], decision_id: Optional[str], cluster: Optional[str]
) -> str:
    rec_decision = record.get("decision_id") or _monitoring(record).get("decision_id")
    if rec_decision:
        return rec_decision
    if decision_id:
        return decision_id
    return f"promotion_{cluster}" if cluster else ""


# ============================================================================
# 6. COLLECTOR
# ============================================================================


class OutcomeCollectorV01:
    """Normalizes operational records into PostPromotionOutcome objects.

    COLLECT / NORMALIZE only - no stability or lifecycle logic.
    """

    def collect_from_soft_gate_audit(
        self,
        records: Sequence[Dict[str, Any]],
        decision_id: Optional[str] = None,
        cluster_id: Optional[str] = None,
    ) -> List[PostPromotionOutcome]:
        outcomes: List[PostPromotionOutcome] = []
        seen_keys: set[str] = set()

        for idx, record in enumerate(records):
            cluster = _resolve_cluster(record, cluster_id)

            # Filtering: when a target id is given and the record carries a
            # different explicit one, skip it.
            if cluster_id and cluster and cluster != cluster_id:
                continue
            did = _resolve_decision_id(record, decision_id, cluster)
            if decision_id and did and did != decision_id:
                continue

            action = _action(record)
            enforcement = bool(_field(record, "enforcement", False))
            signals = _extract_signals(record, action, enforcement)
            result = _classify_result(record, action, signals)

            # Dedupe on audit_id when present, else a content key.
            audit_id = record.get("audit_id")
            dedupe_key = audit_id or f"{did}|{_field(record,'timestamp','')}|{result}|{idx}"
            if audit_id and audit_id in seen_keys:
                continue
            seen_keys.add(dedupe_key if not audit_id else audit_id)

            outcomes.append(PostPromotionOutcome(
                outcome_id=audit_id or f"oc_{idx}",
                decision_id=did,
                cluster_id=cluster or "",
                timestamp=_field(record, "timestamp", "") or "",
                result=result,
                latency_ms=record.get("latency_ms"),
                environment=record.get("environment"),
                participant_id=record.get("participant_id"),
                signals=signals,
            ))
        return outcomes

    def collect_from_experience_db(
        self,
        records: Sequence[Dict[str, Any]],
        decision_id: str,
        cluster_id: str,
    ) -> List[PostPromotionOutcome]:
        """Secondary path: experience_db rows -> outcomes (mini success -> result)."""
        outcomes: List[PostPromotionOutcome] = []
        for idx, record in enumerate(records):
            mini = record.get("mini_results") or []
            success = any(bool(m.get("success")) for m in mini) if mini else False
            outcomes.append(PostPromotionOutcome(
                outcome_id=f"xp_{idx}",
                decision_id=decision_id,
                cluster_id=cluster_id,
                timestamp=record.get("timestamp", "") or "",
                result="success" if success else "failure",
                latency_ms=None,
                environment=None,
                participant_id=None,
                signals=["experience_db_source"],
            ))
        return outcomes


# ============================================================================
# 7. SERIALIZATION / CLI
# ============================================================================


def outcomes_to_dict(outcomes: Sequence[PostPromotionOutcome]) -> Dict[str, Any]:
    dist: Dict[str, int] = {}
    for o in outcomes:
        dist[o.result] = dist.get(o.result, 0) + 1
    return {
        "version": "outcome_collector_v01",
        "num_outcomes": len(outcomes),
        "result_distribution": dist,
        "outcomes": [
            {
                "outcome_id": o.outcome_id,
                "decision_id": o.decision_id,
                "cluster_id": o.cluster_id,
                "timestamp": o.timestamp,
                "result": o.result,
                "latency_ms": o.latency_ms,
                "environment": o.environment,
                "participant_id": o.participant_id,
                "signals": o.signals,
            }
            for o in outcomes
        ],
    }


def load_audit_log(path: str | Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    p = Path(path)
    if not p.exists():
        return records
    with p.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def build_collector_report(
    audit_log_path: str | Path,
    *,
    decision_id: Optional[str] = None,
    cluster_id: Optional[str] = None,
) -> Dict[str, Any]:
    records = load_audit_log(audit_log_path)
    outcomes = OutcomeCollectorV01().collect_from_soft_gate_audit(
        records, decision_id=decision_id, cluster_id=cluster_id
    )
    out = outcomes_to_dict(outcomes)
    out["audit_log"] = str(audit_log_path)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5 Stage 7: Real Outcome Collector"
    )
    parser.add_argument(
        "--audit-log",
        default="no_stall/soft_gate/audit/decision_output_audit.jsonl",
        help="soft_gate audit JSONL (input)",
    )
    parser.add_argument("--decision-id", default=None)
    parser.add_argument("--cluster-id", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    report = build_collector_report(
        args.audit_log, decision_id=args.decision_id, cluster_id=args.cluster_id
    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"Collected: {report['num_outcomes']} outcomes "
        f"({report['result_distribution']})"
    )
    for o in report["outcomes"][:10]:
        print(
            f"  [{o['result']:<10}] {o['cluster_id'] or '?'} "
            f"signals={o['signals']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
