#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CONTROL_LAYER_V01 Self-Check: Decision Engine for Staging Observation

Purpose:
  Read routing_decisions_v01.jsonl → Detect anomalies → Generate actionable report

  This is NOT a monitoring tool. It's a DECISION ENGINE.
  Input: "what went wrong"
  Output: "what to do next"

Key design principles:
  1. Escalation/repeated_fallback = SYSTEM BREAKDOWN (immediate cap)
  2. Detect silent_degradation (fallback masking primary failure)
  3. Anomaly: 3-stage (OK / WARNING / CRITICAL) not linear
  4. Every report must have DECISION (Continue / Adjust / Stop)
  5. Expose fallback_is_masking_failure flag (not hidden)
"""

import json
import sys
import uuid
from pathlib import Path
from collections import defaultdict, Counter
from typing import Dict, List, Any, Tuple
from datetime import datetime


# ============================================================================
# METRICS COMPUTATION
# ============================================================================

def load_observation_logs(log_path: str) -> List[Dict[str, Any]]:
    """Load JSONL observation logs."""
    logs = []
    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        logs.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
    except FileNotFoundError:
        return []
    return logs


def compute_metrics(logs: List[Dict]) -> Dict[str, Any]:
    """Compute 6 core metrics."""
    if not logs:
        return {
            "circuit_open_rate": 0,
            "fallback_rate": 0,
            "escalation_rate": 0,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0,
            "recovery_success": 0,
        }

    total = len(logs)

    # Metric 1: Circuit opens
    circuit_opens = 0
    previous_state = "closed"
    for log in logs:
        current = log.get("circuit_state", "closed")
        if previous_state == "closed" and current == "open":
            circuit_opens += 1
        previous_state = current

    # Metric 2: Fallback rate
    fallbacks = sum(1 for log in logs if not log.get("should_execute", True))

    # Metric 3: Escalation rate
    escalations = sum(1 for log in logs if "ESCALATION" in log.get("fallback_reason", ""))

    # Metric 4: Repeated fallbacks (threshold breaches)
    threshold_breaches = 0
    previous_count = {}
    for log in logs:
        op = log.get("original_operation", "unknown")
        count = log.get("consecutive_fallback_count", 0)
        prev = previous_count.get(op, 0)
        if prev < 5 and count >= 5:
            threshold_breaches += 1
        previous_count[op] = count

    # Metric 5: False positive opens
    false_positives = 0
    previous_state = "closed"
    for log in logs:
        current = log.get("circuit_state", "closed")
        if previous_state == "open" and current == "closed":
            false_positives += 1
        previous_state = current

    # Metric 6: Recovery success
    recoveries = false_positives  # Same as false positives for now

    return {
        "circuit_open_rate": circuit_opens,
        "fallback_rate": fallbacks / total,
        "escalation_rate": escalations,
        "repeated_fallback_count": threshold_breaches,
        "false_positive_opens": false_positives / circuit_opens if circuit_opens > 0 else 0,
        "recovery_success": recoveries,
        "total_logs": total,
    }


# ============================================================================
# ANOMALY DETECTION & 3-STAGE NORMALIZATION
# ============================================================================

def normalize_anomaly(value: float, threshold: float, high_threshold: float = None) -> float:
    """
    Normalize anomaly to 3 stages: OK (0) / WARNING (0.5) / CRITICAL (1.0)

    Args:
      value: actual metric value
      threshold: OK threshold
      high_threshold: CRITICAL threshold (default: threshold * 2)
    """
    if high_threshold is None:
        high_threshold = threshold * 2

    if value <= threshold:
        return 0.0
    elif value <= high_threshold:
        return 0.5
    else:
        return 1.0


def detect_anomalies(metrics: Dict, logs: List[Dict]) -> Dict[str, Any]:
    """
    Detect anomalies and compute anomaly scores (0-1).

    Uses 3-stage normalization, not linear.
    """
    anomalies = {}

    # Anomaly 1: circuit_open_rate
    # Good: < 5/hr, Warning: 5-10/hr, Critical: > 10/hr
    anomalies["circuit_open_rate"] = normalize_anomaly(
        metrics["circuit_open_rate"],
        threshold=5,
        high_threshold=10
    )

    # Anomaly 2: fallback_rate
    # Good: < 5%, Warning: 5-15%, Critical: > 15%
    fallback_pct = metrics["fallback_rate"] * 100
    anomalies["fallback_rate"] = normalize_anomaly(
        fallback_pct,
        threshold=5,
        high_threshold=15
    )

    # Anomaly 3: escalation_rate (CRITICAL: immediate cap)
    # Good: 0, Warning: 1-3, Critical: > 3
    escalation_norm = normalize_anomaly(
        metrics["escalation_rate"],
        threshold=0,
        high_threshold=3
    )
    anomalies["escalation_rate"] = escalation_norm

    # Anomaly 4: repeated_fallback_count (CRITICAL: immediate cap)
    # Good: 0, Warning: 1, Critical: > 1
    repeated_norm = normalize_anomaly(
        metrics["repeated_fallback_count"],
        threshold=0,
        high_threshold=1
    )
    anomalies["repeated_fallback_count"] = repeated_norm

    # Anomaly 5: false_positive_opens
    # Good: < 5%, Warning: 5-20%, Critical: > 20%
    fp_pct = metrics["false_positive_opens"] * 100
    anomalies["false_positive_opens"] = normalize_anomaly(
        fp_pct,
        threshold=5,
        high_threshold=20
    )

    # Anomaly 6: Silent degradation detection
    # Fallback works but primary operation fails consistently
    fallback_success = detect_silent_degradation(logs)
    anomalies["silent_degradation_risk"] = fallback_success["risk_score"]

    return anomalies


def detect_silent_degradation(logs: List[Dict]) -> Dict[str, Any]:
    """
    Detect: fallback succeeds, but primary operation rarely succeeds.

    This is a CRITICAL blind spot: system appears healthy (low fallback)
    but is actually heavily relying on fallback.

    Enhanced detection (v02 prep):
      - fallback_ratio > 30%: WARNING (masking failure)
      - fallback_ratio > 70%: CRITICAL (system mostly broken, hiding it)
    """
    if not logs:
        return {"risk_score": 0.0, "masking_failure": False, "critical_severity": False}

    # Group by operation: count fallback vs execute
    op_stats = defaultdict(lambda: {"execute": 0, "fallback": 0})

    for log in logs:
        op = log.get("original_operation", "unknown")
        if log.get("should_execute", True):
            op_stats[op]["execute"] += 1
        else:
            op_stats[op]["fallback"] += 1

    # Detect: operation with high fallback ratio but low overall visibility
    risk_score = 0.0
    masking_ops = []
    critical_operations = []

    for op, stats in op_stats.items():
        total = stats["execute"] + stats["fallback"]
        if total < 10:  # Need minimum sample size
            continue

        fallback_ratio = stats["fallback"] / total

        # Enhanced detection: distinguish WARNING vs CRITICAL
        if fallback_ratio > 0.3:
            # Score based on how much fallback is being used
            risk_contribution = min(1.0, (fallback_ratio - 0.3) * 2)
            risk_score = max(risk_score, risk_contribution)

            severity = "WARNING"
            if fallback_ratio > 0.7:
                severity = "CRITICAL"
                critical_operations.append({
                    "operation": op,
                    "fallback_ratio": round(fallback_ratio, 2),
                    "total_requests": total,
                    "severity": severity,
                    "reason": "Primary operation failing >70% of time, system mostly hidden"
                })
            else:
                masking_ops.append({
                    "operation": op,
                    "fallback_ratio": round(fallback_ratio, 2),
                    "total_requests": total,
                    "severity": severity
                })

    return {
        "risk_score": risk_score,
        "masking_failure": len(masking_ops) > 0 or len(critical_operations) > 0,
        "affected_operations": masking_ops,
        "critical_severity": len(critical_operations) > 0,
        "critical_operations": critical_operations,
    }


# ============================================================================
# PATTERN MATCHING & SUGGESTIONS
# ============================================================================

PATTERN_SUGGESTIONS = {
    "escalation_fired": {
        "severity": "CRITICAL",
        "title": "Escalation Triggered",
        "description": "Operation exhausted fallback chain (5+ consecutive failures)",
        "actions": [
            "1. [URGENT] Verify: Is the primary service actually down?",
            "2. [DEBUG] Check: Is fallback target also failing?",
            "3. [QUICK FIX] Add secondary fallback operation",
            "4. [CONFIG] Increase timeout_threshold (+2s)?",
            "5. [EMERGENCY] Disable operation, return graceful degradation"
        ]
    },

    "circuit_flapping": {
        "severity": "WARNING",
        "title": "Circuit Breaker Flapping",
        "description": "Circuits opening frequently but recovering (false positives > 5%)",
        "actions": [
            "1. [INVESTIGATE] Why are error spikes transient?",
            "2. [TUNE] Increase threshold: 50% → 60% → 70%",
            "3. [WINDOW] Extend rolling window: 5min → 10min",
            "4. [COOLDOWN] Try longer cooldown: 60s → 120s"
        ]
    },

    "high_fallback_rate": {
        "severity": "WARNING",
        "title": "High Fallback Rate",
        "description": "Many requests using fallback, but escalation not triggered yet",
        "actions": [
            "1. [DIAGNOSE] Which operations are falling back most?",
            "2. [CHECK] Are those operations actually degraded?",
            "3. [CONFIG] Lower error_rate threshold: 50% → 40%?",
            "4. [MONITOR] Watch for escalation_rate spike next 24h"
        ]
    },

    "silent_degradation": {
        "severity": "WARNING",
        "title": "Silent Degradation Risk",
        "description": "Fallback is succeeding, but primary operation is failing consistently",
        "actions": [
            "1. [CRITICAL] System is HIDING failures via fallback",
            "2. [VALIDATE] Disable fallback temporarily → verify primary is broken",
            "3. [ROOT CAUSE] Why is primary operation failing?",
            "4. [SEPARATE METRICS] Track primary_success_rate separately",
            "5. [ALERT] Need monitoring for 'fallback overuse'"
        ]
    },

    "high_false_positive": {
        "severity": "WARNING",
        "title": "High False Positive Open Rate",
        "description": "Circuits recovering without action (threshold too sensitive)",
        "actions": [
            "1. [OBSERVATION] {fp_pct}% of opens recovered without intervention",
            "2. [HYPOTHESIS] 50% threshold is too low for natural variance",
            "3. [TEST] Try: 50% → 60% → 70%",
            "4. [VALIDATE] Re-measure false_positive rate"
        ]
    },

    "healthy": {
        "severity": "OK",
        "title": "System Healthy",
        "description": "All metrics within normal ranges",
        "actions": [
            "✓ Continue observation, no action required"
        ]
    }
}


def match_patterns(anomalies: Dict, metrics: Dict) -> List[Tuple[str, float]]:
    """
    Match detected anomalies to patterns.
    Returns list of (pattern_name, severity_score).
    """
    patterns = []

    # Pattern 1: Escalation fired (HIGHEST PRIORITY)
    if metrics["escalation_rate"] > 0:
        patterns.append(("escalation_fired", 1.0))

    # Pattern 2: Silent degradation
    elif anomalies["silent_degradation_risk"] > 0.3:
        patterns.append(("silent_degradation", anomalies["silent_degradation_risk"]))

    # Pattern 3: Circuit flapping
    elif anomalies["false_positive_opens"] > 0.3:
        patterns.append(("circuit_flapping", anomalies["false_positive_opens"]))

    # Pattern 4: High fallback rate
    elif anomalies["fallback_rate"] > 0.3:
        patterns.append(("high_fallback_rate", anomalies["fallback_rate"]))

    # Pattern 5: High false positives (without recovery)
    elif metrics["false_positive_opens"] > 0:
        patterns.append(("high_false_positive", anomalies["false_positive_opens"]))

    # Pattern 6: Healthy
    else:
        patterns.append(("healthy", 0.0))

    return patterns


def get_suggestions(pattern_name: str, metrics: Dict, logs: List[Dict] = None) -> Dict:
    """Get suggestions for matched pattern."""
    suggestion = PATTERN_SUGGESTIONS.get(pattern_name, PATTERN_SUGGESTIONS["healthy"])

    # Template variable substitution
    actions = []
    for action in suggestion["actions"]:
        # Replace common variables
        action_filled = action.format(
            fp_pct=f"{metrics['false_positive_opens']*100:.1f}",
            circuit_opens=metrics["circuit_open_rate"],
            escalations=metrics["escalation_rate"]
        )
        actions.append(action_filled)

    return {
        "pattern": pattern_name,
        "severity": suggestion["severity"],
        "title": suggestion["title"],
        "description": suggestion["description"],
        "suggested_actions": actions
    }


# ============================================================================
# HEALTH SCORE CALCULATION
# ============================================================================

def calculate_health_score(anomalies: Dict, metrics: Dict, critical_degradation: bool = False) -> int:
    """
    Calculate health score 0-100.

    Design principle: Use hard caps for CRITICAL anomalies.
    - Critical silent degradation (>70% fallback) = CAP at 25 (SEVERE)
    - Escalation or repeated_fallback triggered = IMMEDIATE CAP at 60 or 40
    - Other anomalies use weighted reduction
    """
    score = 100

    # IMMEDIATE CAPS (system breakdown)
    if critical_degradation:
        return 25  # SEVERE: system mostly broken, hiding it via fallback

    if metrics["escalation_rate"] > 0:
        return 60  # CRITICAL: system gave up on fallback

    if metrics["repeated_fallback_count"] > 0:
        return 40  # SEVERE: multiple operations exhausted

    # Weighted reduction for other anomalies
    score -= anomalies["circuit_open_rate"] * 30
    score -= anomalies["fallback_rate"] * 15
    score -= anomalies["false_positive_opens"] * 15
    score -= anomalies["silent_degradation_risk"] * 20

    return max(0, int(score))


def score_to_status(score: int) -> str:
    """Convert health score to status."""
    if score >= 80:
        return "HEALTHY"
    elif score >= 70:
        return "CAUTION"
    elif score >= 50:
        return "WARNING"
    elif score >= 20:
        return "CRITICAL"
    else:
        return "SEVERE"


# ============================================================================
# DECISION ENGINE
# ============================================================================

def generate_decision(health_score: int, patterns: List[Tuple[str, float]]) -> Dict[str, Any]:
    """
    Generate actionable decision for staging team.

    Output format:
      - continue: staging can continue
      - adjust: configuration tuning needed
      - stop: critical issue, stop staging
    """
    top_pattern = patterns[0][0] if patterns else "healthy"

    if health_score >= 70:
        return {
            "recommendation": "continue",
            "next_steps": "Continue observation. Recheck in 12h.",
            "priority": "LOW"
        }
    elif health_score >= 50:
        if top_pattern in ["circuit_flapping", "high_false_positive"]:
            return {
                "recommendation": "adjust",
                "next_steps": "Tune thresholds (error_rate%, timeout). Retest.",
                "priority": "MEDIUM"
            }
        else:
            return {
                "recommendation": "adjust",
                "next_steps": "Add fallback chain. Revalidate.",
                "priority": "MEDIUM"
            }
    else:
        # score < 50 = escalation or repeated_fallback
        return {
            "recommendation": "stop",
            "next_steps": "Stop staging. Investigate root cause. Escalate to dev.",
            "priority": "CRITICAL"
        }


# ============================================================================
# REPORT GENERATION
# ============================================================================

def generate_json_report(
    logs: List[Dict],
    metrics: Dict,
    anomalies: Dict,
    health_score: int,
    patterns: List[Tuple[str, float]],
    decision: Dict
) -> Dict[str, Any]:
    """Generate machine-readable JSON report."""
    degradation = detect_silent_degradation(logs)

    return {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "health_score": health_score,
        "status": score_to_status(health_score),
        "decision": decision,

        "metrics": {
            "circuit_open_rate": round(metrics["circuit_open_rate"], 2),
            "fallback_rate": round(metrics["fallback_rate"], 4),
            "escalation_rate": metrics["escalation_rate"],
            "repeated_fallback_count": metrics["repeated_fallback_count"],
            "false_positive_opens": round(metrics["false_positive_opens"], 2),
            "recovery_success": metrics["recovery_success"],
        },

        "anomalies": {k: round(v, 2) for k, v in anomalies.items()},

        "patterns_detected": [
            {
                "pattern": name,
                "severity": get_suggestions(name, metrics)["severity"],
                "suggestions": get_suggestions(name, metrics)["suggested_actions"]
            }
            for name, _ in patterns[:2]  # Top 2 patterns
        ],

        "fallback_is_masking_failure": degradation["masking_failure"],
        "critical_degradation_severity": degradation.get("critical_severity", False),
        "degradation_details": degradation,

        "logs_analyzed": metrics["total_logs"],
    }


def generate_markdown_report(
    metrics: Dict,
    anomalies: Dict,
    health_score: int,
    patterns: List[Tuple[str, float]],
    decision: Dict,
    degradation: Dict
) -> str:
    """Generate human-readable Markdown report."""
    report = f"""# CONTROL_LAYER_V01 HEALTH REPORT
## {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}

---

## HEALTH SCORE: {health_score}/100 [{score_to_status(health_score)}]

**Decision:** {decision['recommendation'].upper()}

---

## METRICS SNAPSHOT

| Metric | Value | Status |
|--------|-------|--------|
| circuit_open_rate | {metrics['circuit_open_rate']:.1f}/hr | {"✓" if anomalies['circuit_open_rate'] == 0 else "✗"} |
| fallback_rate | {metrics['fallback_rate']*100:.1f}% | {"✓" if anomalies['fallback_rate'] == 0 else "✗"} |
| escalation_rate | {metrics['escalation_rate']} | {"✓" if metrics['escalation_rate'] == 0 else "✗ CRITICAL"} |
| repeated_fallback_count | {metrics['repeated_fallback_count']} | {"✓" if metrics['repeated_fallback_count'] == 0 else "✗ SEVERE"} |
| false_positive_opens | {metrics['false_positive_opens']*100:.1f}% | {"✓" if anomalies['false_positive_opens'] == 0 else "✗"} |
| recovery_success | {metrics['recovery_success']} | {"✓" if metrics['recovery_success'] > 0 else "-"} |

---

## ISSUES DETECTED

"""

    if patterns and patterns[0][0] != "healthy":
        for pattern_name, severity in patterns[:3]:
            suggestion = get_suggestions(pattern_name, metrics)
            report += f"""
### [{suggestion['severity']}] {suggestion['title']}

**Description:** {suggestion['description']}

**Suggested Actions:**
"""
            for action in suggestion['suggested_actions']:
                report += f"- {action}\n"

    else:
        report += "✓ No issues detected. System operating normally.\n"

    report += f"""

---

## CRITICAL FLAGS

**fallback_is_masking_failure:** {str(degradation['masking_failure']).upper()}

"""
    if degradation.get('critical_severity', False) and degradation.get('critical_operations'):
        report += f"""
[SEVERE] System is MOSTLY BROKEN but hiding it via fallback

Critical operations (>70% fallback):
"""
        for op_info in degradation['critical_operations']:
            report += f"  - {op_info['operation']}: {op_info['fallback_ratio']*100:.0f}% fallback (n={op_info['total_requests']})\n"
            report += f"    Reason: {op_info['reason']}\n"
        report += "\n"

    if degradation['affected_operations']:
        report += f"""
⚠️ **WARNING:** System is HIDING failures via fallback.

Affected operations:
"""
        for op_info in degradation['affected_operations']:
            report += f"  - {op_info['operation']}: {op_info['fallback_ratio']*100:.0f}% fallback (n={op_info['total_requests']})\n"

    report += f"""

---

## DECISION

"""
    if decision['recommendation'] == 'continue':
        report += "- [x] Continue staging\n- [ ] Adjust configuration\n- [ ] Stop and investigate\n"
    elif decision['recommendation'] == 'adjust':
        report += "- [ ] Continue staging\n- [x] Adjust configuration\n- [ ] Stop and investigate\n"
    else:
        report += "- [ ] Continue staging\n- [ ] Adjust configuration\n- [x] Stop and investigate\n"

    report += f"""

**Next steps:** {decision['next_steps']}

**Priority:** {decision['priority']}

---

**Logs analyzed:** {metrics['total_logs']}
"""

    return report


# ============================================================================
# DECISION LOGGING (for governance + v02 learning)
# ============================================================================

def log_decision(
    health_score: int,
    decision: Dict[str, Any],
    metrics: Dict[str, Any],
    anomalies: Dict[str, Any],
    patterns: List[Tuple[str, float]],
    degradation: Dict[str, Any],
    log_path: str
) -> None:
    """
    Log every self-check decision to decision log.

    Enables:
      - Audit trail for all tuning decisions
      - False positive rate measurement (was CAUTION decision justified?)
      - v02 learning data (what decisions led to good outcomes?)
      - Compliance tracking (show governance)
    """
    decision_id = str(uuid.uuid4())

    decision_log_entry = {
        "decision_id": decision_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "health_score": health_score,
        "status": score_to_status(health_score),
        "decision": decision["recommendation"],
        "priority": decision["priority"],

        "detected_patterns": [
            {"pattern": name, "confidence": round(confidence, 2)}
            for name, confidence in patterns[:3]
        ],

        "metrics": {
            "circuit_open_rate": round(metrics["circuit_open_rate"], 2),
            "fallback_rate": round(metrics["fallback_rate"], 4),
            "escalation_rate": metrics["escalation_rate"],
            "repeated_fallback_count": metrics["repeated_fallback_count"],
            "false_positive_opens": round(metrics["false_positive_opens"], 2),
            "recovery_success": metrics["recovery_success"],
            "total_logs": metrics["total_logs"],
        },

        "anomalies": {k: round(v, 2) for k, v in anomalies.items()},

        "fallback_is_masking_failure": degradation["masking_failure"],
        "affected_operations": degradation.get("affected_operations", []),

        "reason": decision["next_steps"],
    }

    # Append to decision log
    decision_log_path = Path(log_path).parent / "self_check_decisions_v01.jsonl"
    try:
        with open(decision_log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(decision_log_entry) + '\n')
    except Exception as e:
        print(f"[WARN] Failed to write decision log: {e}", file=sys.stderr)


# ============================================================================
# MAIN
# ============================================================================

def build_report(log_path: str) -> Dict[str, Any]:
    """Build complete self-check report."""
    logs = load_observation_logs(log_path)

    if not logs:
        return {
            "status": "ERROR",
            "message": "No logs found",
            "json_report": None,
            "markdown_report": None
        }

    metrics = compute_metrics(logs)
    anomalies = detect_anomalies(metrics, logs)
    degradation = detect_silent_degradation(logs)
    patterns = match_patterns(anomalies, metrics)
    health_score = calculate_health_score(anomalies, metrics, critical_degradation=degradation.get("critical_severity", False))
    decision = generate_decision(health_score, patterns)

    json_report = generate_json_report(logs, metrics, anomalies, health_score, patterns, decision)
    markdown_report = generate_markdown_report(metrics, anomalies, health_score, patterns, decision, degradation)

    return {
        "status": "OK",
        "json_report": json_report,
        "markdown_report": markdown_report,
        "health_score": health_score,
        "decision": decision,
        "metrics": metrics,
        "anomalies": anomalies,
        "patterns": patterns,
        "degradation": degradation
    }


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        log_path = "logs/routing_decisions_v01.jsonl"
    else:
        log_path = sys.argv[1]

    result = build_report(log_path)

    if result["status"] != "OK":
        print(f"[ERROR] {result['message']}")
        return

    # Log decision for governance + v02 learning
    log_decision(
        health_score=result["health_score"],
        decision=result["decision"],
        metrics=result["metrics"],
        anomalies=result["anomalies"],
        patterns=result["patterns"],
        degradation=result["degradation"],
        log_path=log_path
    )

    # Print markdown to console
    print(result["markdown_report"])

    # Write JSON report
    report_path = Path(log_path).parent / "self_check_report_v01.json"
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(result["json_report"], f, indent=2)
    print(f"\n[INFO] JSON report written to: {report_path}")

    # Inform about decision log
    decision_log_path = Path(log_path).parent / "self_check_decisions_v01.jsonl"
    print(f"[INFO] Decision logged to: {decision_log_path}")


if __name__ == "__main__":
    main()
