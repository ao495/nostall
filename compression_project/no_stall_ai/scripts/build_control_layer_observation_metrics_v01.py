#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Metrics collector for CONTROL_LAYER_V01 observation logs.

Reads routing_decisions_v01.jsonl and computes 6 key staging metrics:
  1. circuit_open_rate         - How often circuits open (per operation, total)
  2. fallback_to_code_fix_rate - What % of requests use fallback
  3. escalation_rate           - How often escalation is triggered
  4. repeated_fallback_count   - Consecutive fallbacks that exhaust (reach threshold)
  5. false_positive_open_count - Circuits that opened but service recovered
  6. recovery_success_count    - Times circuit returned to CLOSED
"""

import json
import sys
from pathlib import Path
from collections import defaultdict, Counter
from typing import Dict, List, Any


def load_observation_logs(log_path: str) -> List[Dict[str, Any]]:
    """Load JSONL observation logs."""
    logs = []
    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        logs.append(json.loads(line))
                    except json.JSONDecodeError as e:
                        print(f"[WARN] Skipping malformed JSON: {e}", file=sys.stderr)
                        continue
    except FileNotFoundError:
        print(f"[ERROR] Log file not found: {log_path}", file=sys.stderr)
        return []

    return logs


def compute_circuit_open_rate(logs: List[Dict]) -> Dict[str, Any]:
    """
    Metric 1: How often do circuits open?

    Returns:
      - total_opens: count
      - by_operation: dict of operation -> open_count
      - rate: opens_per_decision (0.0 - 1.0)
    """
    total_opens = 0
    by_operation = defaultdict(int)

    previous_state = "closed"

    for log in logs:
        current_state = log.get("circuit_state", "closed")
        operation = log.get("original_operation", "unknown")

        # Detect open transition
        if previous_state == "closed" and current_state == "open":
            total_opens += 1
            by_operation[operation] += 1

        previous_state = current_state

    total_decisions = len(logs)
    rate = total_opens / total_decisions if total_decisions > 0 else 0.0

    return {
        "total_opens": total_opens,
        "by_operation": dict(by_operation),
        "rate": round(rate, 4),
        "decisions": total_decisions,
    }


def compute_fallback_rate(logs: List[Dict]) -> Dict[str, Any]:
    """
    Metric 2: What % of requests use fallback to code_fix?

    Returns:
      - fallback_count: count of should_execute=false
      - by_operation: dict of operation -> fallback_count
      - rate: fallbacks / total (0.0 - 1.0)
    """
    fallback_count = 0
    by_operation = defaultdict(int)

    for log in logs:
        if not log.get("should_execute", True):
            fallback_count += 1
            operation = log.get("original_operation", "unknown")
            by_operation[operation] += 1

    total_decisions = len(logs)
    rate = fallback_count / total_decisions if total_decisions > 0 else 0.0

    return {
        "fallback_count": fallback_count,
        "by_operation": dict(by_operation),
        "rate": round(rate, 4),
        "decisions": total_decisions,
    }


def compute_escalation_rate(logs: List[Dict]) -> Dict[str, Any]:
    """
    Metric 3: How often is escalation triggered?

    Returns:
      - escalations: count of "ESCALATION" in fallback_reason
      - by_operation: dict of operation -> escalation_count
      - rate: escalations / total (0.0 - 1.0)
    """
    escalations = 0
    by_operation = defaultdict(int)

    for log in logs:
        fallback_reason = log.get("fallback_reason", "")
        if "ESCALATION" in fallback_reason:
            escalations += 1
            operation = log.get("original_operation", "unknown")
            by_operation[operation] += 1

    total_decisions = len(logs)
    rate = escalations / total_decisions if total_decisions > 0 else 0.0

    return {
        "escalations": escalations,
        "by_operation": dict(by_operation),
        "rate": round(rate, 4),
        "decisions": total_decisions,
    }


def compute_repeated_fallback_count(logs: List[Dict]) -> Dict[str, Any]:
    """
    Metric 4: Consecutive fallbacks that exceed threshold (reach escalation).

    Returns:
      - repeated_fallback_sequences: count of transitions from count < 5 → count >= 5
      - max_consecutive_per_operation: dict of operation -> max consecutive count seen
      - threshold: default escalation threshold (5)
    """
    threshold = 5
    repeated = 0
    max_consecutive = defaultdict(int)

    previous_count = {}

    for log in logs:
        operation = log.get("original_operation", "unknown")
        consecutive = log.get("consecutive_fallback_count", 0)

        # Track max per operation
        if consecutive > max_consecutive[operation]:
            max_consecutive[operation] = consecutive

        # Detect crossing threshold (from < 5 to >= 5)
        prev = previous_count.get(operation, 0)
        if prev < threshold and consecutive >= threshold:
            repeated += 1

        previous_count[operation] = consecutive

    return {
        "threshold_breaches": repeated,
        "max_consecutive_per_operation": dict(max_consecutive),
        "threshold": threshold,
    }


def compute_false_positive_opens(logs: List[Dict]) -> Dict[str, Any]:
    """
    Metric 5: Circuits that opened but service recovered (false positives).

    Returns:
      - false_positives: count of OPEN → CLOSED without explicit recovery
      - by_operation: dict of operation -> false_positive_count
    """
    false_positives = 0
    by_operation = defaultdict(int)

    previous_state = "closed"

    for log in logs:
        current_state = log.get("circuit_state", "closed")
        operation = log.get("original_operation", "unknown")

        # Detect recovery without explicit HALF_OPEN (false positive = circuit opened unnecessarily)
        if previous_state == "open" and current_state == "closed":
            false_positives += 1
            by_operation[operation] += 1

        previous_state = current_state

    return {
        "false_positives": false_positives,
        "by_operation": dict(by_operation),
    }


def compute_recovery_success(logs: List[Dict]) -> Dict[str, Any]:
    """
    Metric 6: Times circuit returned to CLOSED state.

    Returns:
      - total_recoveries: count of OPEN → CLOSED transitions
      - by_operation: dict of operation -> recovery_count
    """
    total_recoveries = 0
    by_operation = defaultdict(int)

    previous_state = "closed"

    for log in logs:
        current_state = log.get("circuit_state", "closed")
        operation = log.get("original_operation", "unknown")

        if previous_state == "open" and current_state == "closed":
            total_recoveries += 1
            by_operation[operation] += 1

        previous_state = current_state

    return {
        "total_recoveries": total_recoveries,
        "by_operation": dict(by_operation),
    }


def build_metrics_report(log_path: str) -> Dict[str, Any]:
    """Build complete metrics report from observation logs."""
    logs = load_observation_logs(log_path)

    if not logs:
        return {
            "status": "ERROR",
            "message": "No logs found or log file missing",
            "metrics": None,
        }

    report = {
        "status": "OK",
        "total_logs": len(logs),
        "metrics": {
            "circuit_open_rate": compute_circuit_open_rate(logs),
            "fallback_to_code_fix_rate": compute_fallback_rate(logs),
            "escalation_rate": compute_escalation_rate(logs),
            "repeated_fallback_count": compute_repeated_fallback_count(logs),
            "false_positive_opens": compute_false_positive_opens(logs),
            "recovery_success": compute_recovery_success(logs),
        },
    }

    return report


def print_report(report: Dict[str, Any]) -> None:
    """Pretty-print metrics report."""
    print("\n" + "=" * 80)
    print("CONTROL_LAYER_V01 OBSERVATION METRICS")
    print("=" * 80 + "\n")

    if report["status"] != "OK":
        print(f"[ERROR] {report.get('message', 'Unknown error')}")
        return

    print(f"Total logs analyzed: {report['total_logs']}\n")

    metrics = report["metrics"]

    # Metric 1: Circuit opens
    m1 = metrics["circuit_open_rate"]
    print("1. CIRCUIT OPEN RATE")
    print(f"   Total opens: {m1['total_opens']}")
    print(f"   By operation: {m1['by_operation']}")
    print(f"   Rate: {m1['rate']:.2%} ({m1['total_opens']}/{m1['decisions']})\n")

    # Metric 2: Fallback rate
    m2 = metrics["fallback_to_code_fix_rate"]
    print("2. FALLBACK TO CODE_FIX RATE")
    print(f"   Total fallbacks: {m2['fallback_count']}")
    print(f"   By operation: {m2['by_operation']}")
    print(f"   Rate: {m2['rate']:.2%} ({m2['fallback_count']}/{m2['decisions']})\n")

    # Metric 3: Escalations
    m3 = metrics["escalation_rate"]
    print("3. ESCALATION RATE")
    print(f"   Total escalations: {m3['escalations']}")
    print(f"   By operation: {m3['by_operation']}")
    print(f"   Rate: {m3['rate']:.2%} ({m3['escalations']}/{m3['decisions']})\n")

    # Metric 4: Repeated fallbacks
    m4 = metrics["repeated_fallback_count"]
    print("4. REPEATED FALLBACK COUNT (threshold breaches)")
    print(f"   Total breaches: {m4['threshold_breaches']} (threshold={m4['threshold']})")
    print(f"   Max consecutive per operation: {m4['max_consecutive_per_operation']}\n")

    # Metric 5: False positives
    m5 = metrics["false_positive_opens"]
    print("5. FALSE POSITIVE OPENS (recovered without explicit recovery)")
    print(f"   Total false positives: {m5['false_positives']}")
    print(f"   By operation: {m5['by_operation']}\n")

    # Metric 6: Recovery success
    m6 = metrics["recovery_success"]
    print("6. RECOVERY SUCCESS (OPEN -> CLOSED transitions)")
    print(f"   Total recoveries: {m6['total_recoveries']}")
    print(f"   By operation: {m6['by_operation']}\n")

    print("=" * 80 + "\n")


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        log_path = "logs/routing_decisions_v01.jsonl"
        print(f"[INFO] No log path provided. Using default: {log_path}")
    else:
        log_path = sys.argv[1]

    report = build_metrics_report(log_path)
    print_report(report)

    # Also write JSON report
    report_path = Path(log_path).parent / "control_layer_metrics_report_v01.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    print(f"[INFO] Report written to: {report_path}")


if __name__ == "__main__":
    main()
