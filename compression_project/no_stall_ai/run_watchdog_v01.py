#!/usr/bin/env python3
"""
run_watchdog_v01.py - WatchDog Failure Pattern Detection
Monitors metrics_history.jsonl for anomalies and triggers alerts
Data-driven thresholds from 9 real metrics (entry 1-9)
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Tuple
from datetime import datetime, timezone
import statistics


# ============================================================================
# Alert Thresholds (Data-Driven from 9 Real Metrics)
# ============================================================================

THRESHOLDS = {
    "success_rate_min": 75.0,      # Alert if < 75% (observed: 87.5% batch, 100% single)
    "latency_max_ms": 12000,       # Alert if > 12s (observed max: 9,958ms single)
    "consecutive_failures_max": 1, # Alert on 2+ consecutive non-input_errors
    "new_error_category": True,    # Alert on error types: runtime_error, tool_error, integration_error
}

# Expected error types (input_error is normal, not an alert)
EXPECTED_ERROR_CATEGORIES = {"input_error"}

# Alert severities
SEVERITY_LEVELS = {
    "INFO": 0,
    "WARNING": 1,
    "CRITICAL": 2,
}


# ============================================================================
# Data Classes
# ============================================================================

class Alert:
    """Represents a detected anomaly"""

    def __init__(
        self,
        alert_type: str,
        severity: str,
        message: str,
        threshold: Any,
        observed_value: Any,
        metric_index: int = -1,
        run_id: str = "",
        operation: str = "unknown",
    ):
        self.alert_type = alert_type
        self.severity = severity
        self.message = message
        self.threshold = threshold
        self.observed_value = observed_value
        self.metric_index = metric_index
        self.run_id = run_id
        self.operation = operation
        self.timestamp = datetime.now(timezone.utc).isoformat() + "Z"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_type": self.alert_type,
            "severity": self.severity,
            "message": self.message,
            "threshold": self.threshold,
            "observed_value": self.observed_value,
            "metric_index": self.metric_index,
            "run_id": self.run_id,
            "operation": self.operation,
            "timestamp": self.timestamp,
        }


# ============================================================================
# Metric Loading
# ============================================================================

def load_metrics(metrics_file: str = "reports/nostall_os/batch_optimizer/metrics_history.jsonl") -> List[Dict[str, Any]]:
    """Load metrics from JSONL file"""
    metrics = []
    path = Path(metrics_file)

    if not path.exists():
        print(f"[WatchDog] Metrics file not found: {path}")
        return metrics

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.strip():
                    try:
                        metrics.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    except Exception as e:
        print(f"[WatchDog] Error reading metrics: {e}")

    return metrics


# ============================================================================
# Detection Logic
# ============================================================================

def check_success_rate(metrics: List[Dict[str, Any]]) -> List[Alert]:
    """Check if success rate has degraded below threshold"""
    alerts = []

    if not metrics:
        return alerts

    # Check last 10 metrics for rolling average
    window_size = 10
    recent = metrics[-window_size:]

    # Calculate success rate
    total = 0
    successes = 0

    for metric in recent:
        if "total_runs" in metric:
            # Batch mode: aggregate
            total += metric.get("total_runs", 0)
            successes += metric.get("success_count", 0)
        elif "success" in metric:
            # Single mode
            total += 1
            if metric.get("success"):
                successes += 1

    if total > 0:
        success_rate = (successes / total) * 100
        if success_rate < THRESHOLDS["success_rate_min"]:
            # Extract operation from most recent metric
            operation = "unknown"
            if recent:
                operation = recent[-1].get("operation", "unknown")

            alerts.append(
                Alert(
                    alert_type="low_success_rate",
                    severity="WARNING",
                    message=f"Success rate degraded to {success_rate:.1f}% (threshold: {THRESHOLDS['success_rate_min']}%)",
                    threshold=THRESHOLDS["success_rate_min"],
                    observed_value=success_rate,
                    metric_index=len(metrics) - 1,
                    operation=operation,
                )
            )

    return alerts


def check_latency(metrics: List[Dict[str, Any]]) -> List[Alert]:
    """Check if latency has exceeded threshold"""
    alerts = []

    if not metrics:
        return alerts

    # Check last 10 metrics
    window_size = 10
    recent = metrics[-window_size:]

    for i, metric in enumerate(recent):
        actual_index = len(metrics) - window_size + i

        latency_ms = None
        if "avg_latency_ms" in metric:
            latency_ms = metric.get("avg_latency_ms")
        elif "latency_ms" in metric:
            latency_ms = metric.get("latency_ms")

        if latency_ms and latency_ms > THRESHOLDS["latency_max_ms"]:
            run_id = metric.get("run_id", "")
            operation = metric.get("operation", "unknown")
            alerts.append(
                Alert(
                    alert_type="high_latency",
                    severity="INFO",
                    message=f"Latency {latency_ms:.0f}ms exceeds threshold {THRESHOLDS['latency_max_ms']}ms",
                    threshold=THRESHOLDS["latency_max_ms"],
                    observed_value=latency_ms,
                    metric_index=actual_index,
                    run_id=run_id,
                    operation=operation,
                )
            )

    return alerts


def check_error_patterns(metrics: List[Dict[str, Any]]) -> List[Alert]:
    """Detect new error categories"""
    alerts = []

    if not metrics:
        return alerts

    seen_categories = set()

    for i, metric in enumerate(metrics):
        error_category = metric.get("error_category")

        if error_category and error_category not in EXPECTED_ERROR_CATEGORIES:
            if error_category not in seen_categories:
                seen_categories.add(error_category)

                alerts.append(
                    Alert(
                        alert_type="new_error_category",
                        severity="WARNING",
                        message=f"New error category detected: {error_category}",
                        threshold="Expected: {input_error}",
                        observed_value=error_category,
                        metric_index=i,
                        run_id=metric.get("run_id", ""),
                        operation=metric.get("operation", "unknown"),
                    )
                )

        # Also check error_distribution (for batch mode)
        error_dist = metric.get("error_distribution", {})
        for err_type in error_dist.keys():
            if err_type not in EXPECTED_ERROR_CATEGORIES:
                if err_type not in seen_categories:
                    seen_categories.add(err_type)

                    alerts.append(
                        Alert(
                            alert_type="new_error_category",
                            severity="WARNING",
                            message=f"New error category detected: {err_type}",
                            threshold="Expected: {input_error}",
                            observed_value=err_type,
                            metric_index=i,
                            operation=metric.get("operation", "unknown"),
                        )
                    )

    return alerts


def check_consecutive_failures(metrics: List[Dict[str, Any]]) -> List[Alert]:
    """Detect patterns of consecutive failures (excluding input_error)"""
    alerts = []

    if not metrics:
        return alerts

    consecutive_count = 0
    consecutive_category = None
    consecutive_start = 0

    for i, metric in enumerate(metrics):
        failed = False
        error_category = metric.get("error_category")

        # Determine if this is a failure (not input_error)
        if "success" in metric:
            failed = not metric.get("success") and error_category != "input_error"
        elif "failure_count" in metric:
            # Batch mode: check if there are failures beyond input_error
            failure_count = metric.get("failure_count", 0)
            input_errors = metric.get("error_distribution", {}).get("input_error", 0)
            failed = (failure_count - input_errors) > 0
            error_category = None

        if failed:
            if error_category == consecutive_category or consecutive_category is None:
                consecutive_count += 1
                consecutive_category = error_category
                if consecutive_count == 1:
                    consecutive_start = i
            else:
                consecutive_count = 1
                consecutive_category = error_category
                consecutive_start = i

            if consecutive_count >= 2:
                alerts.append(
                    Alert(
                        alert_type="consecutive_failures",
                        severity="CRITICAL",
                        message=f"{consecutive_count} consecutive {consecutive_category} failures",
                        threshold=f"Max {THRESHOLDS['consecutive_failures_max']}",
                        observed_value=consecutive_count,
                        metric_index=i,
                        run_id=metric.get("run_id", ""),
                        operation=metric.get("operation", "unknown"),
                    )
                )
        else:
            consecutive_count = 0
            consecutive_category = None

    return alerts


# ============================================================================
# Report Generation
# ============================================================================

def generate_report(alerts: List[Alert], metrics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generate comprehensive WatchDog report"""

    # Calculate summary stats
    total_alerts = len(alerts)
    critical_alerts = sum(1 for a in alerts if a.severity == "CRITICAL")
    warning_alerts = sum(1 for a in alerts if a.severity == "WARNING")
    info_alerts = sum(1 for a in alerts if a.severity == "INFO")

    # Extract latest metrics for snapshot
    latest_metric = metrics[-1] if metrics else {}

    report = {
        "watchdog_version": "v01",
        "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
        "metrics_analyzed": len(metrics),
        "alert_summary": {
            "total": total_alerts,
            "critical": critical_alerts,
            "warning": warning_alerts,
            "info": info_alerts,
        },
        "system_status": "healthy" if critical_alerts == 0 else "degraded" if warning_alerts == 0 else "alert",
        "alerts": [a.to_dict() for a in alerts],
        "thresholds": THRESHOLDS,
        "latest_metric": {
            "run_id": latest_metric.get("run_id", ""),
            "success": latest_metric.get("success"),
            "latency_ms": latest_metric.get("latency_ms"),
            "error_category": latest_metric.get("error_category"),
        },
    }

    return report


# ============================================================================
# Main Workflow
# ============================================================================

def run_watchdog(metrics_file: str = "reports/nostall_os/batch_optimizer/metrics_history.jsonl") -> Dict[str, Any]:
    """Run complete WatchDog detection"""

    print("=" * 80)
    print("WatchDog v01 - Failure Pattern Detection")
    print("=" * 80)
    print()

    # Load metrics
    metrics = load_metrics(metrics_file)
    print(f"[WatchDog] Loaded {len(metrics)} metrics")

    if not metrics:
        print("[WatchDog] No metrics to analyze")
        return {}

    # Run detection checks
    alerts = []
    alerts.extend(check_success_rate(metrics))
    alerts.extend(check_latency(metrics))
    alerts.extend(check_error_patterns(metrics))
    alerts.extend(check_consecutive_failures(metrics))

    # Generate report
    report = generate_report(alerts, metrics)

    # Display results
    print(f"[WatchDog] Analysis complete: {report['alert_summary']['total']} alerts")
    print()

    if report["alert_summary"]["total"] == 0:
        print("[WatchDog] Status: HEALTHY - No anomalies detected")
        print()
    else:
        print(f"[WatchDog] Status: {report['system_status'].upper()}")
        print(f"  Critical: {report['alert_summary']['critical']}")
        print(f"  Warning:  {report['alert_summary']['warning']}")
        print(f"  Info:     {report['alert_summary']['info']}")
        print()

        if alerts:
            print("[WatchDog] Alerts:")
            for alert in alerts:
                severity_color = alert.severity
                print(f"  [{severity_color:8s}] {alert.alert_type}")
                print(f"             {alert.message}")
                if alert.run_id:
                    print(f"             Run ID: {alert.run_id}")
                print()

    # Print thresholds for reference
    print("[WatchDog] Active Thresholds:")
    print(f"  Success Rate:     >= {THRESHOLDS['success_rate_min']}%")
    print(f"  Max Latency:      <= {THRESHOLDS['latency_max_ms']}ms")
    print(f"  Error Categories: Only {EXPECTED_ERROR_CATEGORIES}")
    print(f"  Consecutive Failures: <= {THRESHOLDS['consecutive_failures_max']}")
    print()

    return report


def write_report(report: Dict[str, Any], output_file: str = "reports/nostall_os/watchdog/watchdog_report.json") -> Path:
    """Write report to file"""

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    return output_path


# ============================================================================
# CLI Interface
# ============================================================================

def main():
    """Run WatchDog and save report"""
    report = run_watchdog()

    if report:
        report_file = write_report(report)
        print(f"[OK] Report saved: {report_file}")
    else:
        print("[WatchDog] No report generated")


if __name__ == "__main__":
    main()
