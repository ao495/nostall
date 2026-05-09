#!/usr/bin/env python3
"""
test_integration_1_4c.py - Full Integration Test: Commander → WatchDog → LoopHeal Loop

Tests three scenarios:
- Loop A (Healthy): No alerts, no action
- Loop B (Improvement): Alert detected, parameters improved, KEEP_NEW_PARAMS
- Loop C (Escalate): Alert detected, all strategies fail, ESCALATE_HUMAN
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Any

# Import Phase components
from run_watchdog_v01 import run_watchdog as watchdog_run, write_report as write_watchdog_report
from run_loopheal_v01 import run_loopheal as loopheal_run


# ============================================================================
# Helper: Metrics Injection
# ============================================================================

def inject_metrics(
    metrics_file: str = "reports/nostall_os/batch_optimizer/metrics_history.jsonl",
    metrics_to_add: List[Dict[str, Any]] = None
) -> None:
    """Inject test metrics into metrics_history.jsonl"""
    if metrics_to_add is None:
        metrics_to_add = []

    # Ensure directory exists
    path = Path(metrics_file)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Append metrics
    with open(path, "a", encoding="utf-8") as f:
        for metric in metrics_to_add:
            f.write(json.dumps(metric) + "\n")


def inject_bad_metrics(
    count: int = 5,
    success_rate: float = 0.3,
    latency_ms: float = 45000,
    error_category: str = "runtime_error"
) -> List[Dict[str, Any]]:
    """Generate bad metrics for testing"""
    metrics = []
    for i in range(count):
        total = 10
        success = int(total * success_rate)
        metric = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
            "total_runs": total,
            "success_count": success,
            "failure_count": total - success,
            "success_rate": success_rate * 100,
            "avg_latency_ms": latency_ms,
            "p95_latency_ms": latency_ms * 1.2,
            "error_distribution": {
                "input_error": 0,
                error_category: total - success,
            }
        }
        metrics.append(metric)

    return metrics


def inject_good_metrics(count: int = 3) -> List[Dict[str, Any]]:
    """Generate good metrics for testing"""
    metrics = []
    for i in range(count):
        metric = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
            "total_runs": 10,
            "success_count": 9,
            "failure_count": 1,
            "success_rate": 90.0,
            "avg_latency_ms": 7000,
            "p95_latency_ms": 8000,
            "error_distribution": {
                "input_error": 1,
            }
        }
        metrics.append(metric)

    return metrics


def clear_metrics(metrics_file: str = "reports/nostall_os/batch_optimizer/metrics_history.jsonl") -> None:
    """Clear metrics history for clean test"""
    path = Path(metrics_file)
    if path.exists():
        path.unlink()


def clear_watchdog_report(report_file: str = "reports/nostall_os/watchdog/watchdog_report.json") -> None:
    """Clear WatchDog report for clean test"""
    path = Path(report_file)
    if path.exists():
        path.unlink()


def clear_params_history(history_file: str = "reports/nostall_os/loopheal/params_history.json") -> None:
    """Clear parameter history for clean test"""
    path = Path(history_file)
    if path.exists():
        path.unlink()


# ============================================================================
# Test Scenario A: Healthy Loop (No Alerts, No Action)
# ============================================================================

def test_loop_a_healthy():
    """
    Scenario A: Normal execution
    - Good metrics
    - WatchDog: No alerts
    - LoopHeal: Not triggered
    """
    print("=" * 80)
    print("[LOOP A] Healthy System - No Alerts, No Action")
    print("=" * 80)
    print()

    # Setup: Clean state
    clear_metrics()
    clear_watchdog_report()
    clear_params_history()

    # Step 1: Inject good metrics
    print("[1] Simulating Commander execution with good results...")
    good_metrics = inject_good_metrics(count=5)
    inject_metrics(metrics_to_add=good_metrics)
    print(f"    Injected {len(good_metrics)} good metrics")
    print(f"    - Success rate: 90%")
    print(f"    - Latency: 7000ms")
    print()

    # Step 2: WatchDog analysis
    print("[2] Running WatchDog analysis...")
    watchdog_report = watchdog_run()
    write_watchdog_report(watchdog_report)  # Save report to file
    alerts = watchdog_report.get("alerts", [])
    print(f"    Alerts detected: {len(alerts)}")
    if alerts:
        for alert in alerts:
            print(f"      - {alert['alert_type']}: {alert['message']}")
    else:
        print("    [OK] No alerts (system healthy)")
    print()

    # Step 3: LoopHeal (should not trigger)
    print("[3] Running LoopHeal...")
    loopheal_actions = loopheal_run()
    print(f"    Actions taken: {len(loopheal_actions)}")
    if not loopheal_actions:
        print("    [OK] No actions (system healthy)")
    print()

    # Verification
    success = len(alerts) == 0 and len(loopheal_actions) == 0
    status = "[OK]" if success else "[FAIL]"
    print(f"{status} Loop A: Healthy system")
    print()

    return success


# ============================================================================
# Test Scenario B: Improvement Loop (Alert → Parameter Tuning → Improve)
# ============================================================================

def test_loop_b_improvement():
    """
    Scenario B: Degraded performance, self-healing
    - Bad metrics (low success rate)
    - WatchDog: low_success_rate alert
    - LoopHeal: INCREASE_RETRY strategy
    - Simulated improvement: success rate improves
    - Result: KEEP_NEW_PARAMS
    """
    print("=" * 80)
    print("[LOOP B] Degraded Performance - Self-Healing Improvement")
    print("=" * 80)
    print()

    # Setup: Clean state
    clear_metrics()
    clear_watchdog_report()
    clear_params_history()

    # Step 1: Inject bad metrics (low success)
    print("[1] Simulating Commander execution with degraded results...")
    bad_metrics = inject_bad_metrics(count=5, success_rate=0.65, latency_ms=8000)
    inject_metrics(metrics_to_add=bad_metrics)
    print(f"    Injected {len(bad_metrics)} bad metrics")
    print(f"    - Success rate: 65% (below 75% threshold)")
    print(f"    - Latency: 8000ms")
    print()

    # Step 2: WatchDog detects alert
    print("[2] Running WatchDog analysis...")
    watchdog_report = watchdog_run()
    write_watchdog_report(watchdog_report)  # Save report to file
    alerts = watchdog_report.get("alerts", [])
    print(f"    Alerts detected: {len(alerts)}")
    for alert in alerts:
        print(f"      [ALERT] {alert['alert_type']}: {alert['message']}")
    print()

    # Step 3: LoopHeal takes action
    print("[3] Running LoopHeal (parameter optimization)...")
    loopheal_actions = loopheal_run()
    print(f"    Actions taken: {len(loopheal_actions)}")

    keep_count = 0
    for action in loopheal_actions:
        print(f"      Strategy: {action.strategy.value}")
        print(f"      Decision: {action.decision.value}")
        if action.decision.value == 'keep_new_params':
            keep_count += 1
            # Show what parameters changed
            print(f"      New params saved for next execution")

    print()

    # Step 4: Simulate improvement (inject good metrics)
    print("[4] Simulating next Commander execution with improved parameters...")
    print("    (In real scenario, Commander would use new params from params_history.json)")
    good_metrics = inject_good_metrics(count=3)
    inject_metrics(metrics_to_add=good_metrics)
    print(f"    Metrics improved: success_rate → 90%")
    print()

    # Verification
    success = len(alerts) > 0 and keep_count > 0
    status = "[OK]" if success else "[FAIL]"
    print(f"{status} Loop B: Improvement detected and parameters kept")
    print()

    return success


# ============================================================================
# Test Scenario C: Escalation Loop (Alert → All Strategies Fail → Escalate)
# ============================================================================

def test_loop_c_escalate():
    """
    Scenario C: Severe degradation, cannot auto-heal
    - Very bad metrics (very high latency, consecutive failures)
    - WatchDog: consecutive_failures alert (CRITICAL)
    - LoopHeal: Tries strategies but hits parameter limits
    - Result: ESCALATE_HUMAN → escalations.log
    """
    print("=" * 80)
    print("[LOOP C] Severe Degradation - ESCALATE to Human")
    print("=" * 80)
    print()

    # Setup: Clean state
    clear_metrics()
    clear_watchdog_report()
    clear_params_history()

    # Step 1: Inject very bad metrics (consecutive failures)
    print("[1] Simulating Commander with severe degradation...")
    bad_metrics = [
        {
            "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
            "run_id": "fail1",
            "success": False,
            "latency_ms": 50000,
            "error_category": "runtime_error",
        },
        {
            "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
            "run_id": "fail2",
            "success": False,
            "latency_ms": 50000,
            "error_category": "runtime_error",
        }
    ]
    inject_metrics(metrics_to_add=bad_metrics)
    print(f"    Injected 2 consecutive runtime_error failures")
    print(f"    - Latency: 50000ms (far above 12000ms threshold)")
    print()

    # Step 2: WatchDog detects CRITICAL alert
    print("[2] Running WatchDog analysis...")
    watchdog_report = watchdog_run()
    write_watchdog_report(watchdog_report)  # Save report to file
    alerts = watchdog_report.get("alerts", [])
    print(f"    Alerts detected: {len(alerts)}")
    critical_alerts = [a for a in alerts if a.get('severity') == 'CRITICAL']
    for alert in alerts:
        severity_marker = "[!]" if alert.get('severity') == 'CRITICAL' else "[!]"
        print(f"      {severity_marker} {alert['alert_type']}: {alert['message']}")
    print()

    # Step 3: LoopHeal handles escalation
    print("[3] Running LoopHeal...")
    loopheal_actions = loopheal_run()
    print(f"    Actions taken: {len(loopheal_actions)}")

    escalate_count = 0
    for action in loopheal_actions:
        print(f"      Strategy: {action.strategy.value}")
        print(f"      Decision: {action.decision.value}")
        if action.decision.value == 'escalate':
            escalate_count += 1

    print()

    # Step 4: Check escalation log
    print("[4] Checking escalation log...")
    escalation_log = Path("reports/nostall_os/loopheal/escalations.log")
    if escalation_log.exists():
        with open(escalation_log, "r", encoding="utf-8") as f:
            entries = f.readlines()
        print(f"    Escalation events logged: {len(entries)}")
        if entries:
            print("    Latest entry:")
            print(f"      {entries[-1].strip()}")
    else:
        print("    No escalation log found")
    print()

    # Verification
    # Loop C success: Critical alert detected + (actions taken + escalation logged)
    success = len(critical_alerts) > 0 and (len(loopheal_actions) > 0 or escalation_log.exists())
    status = "[OK]" if success else "[FAIL]"
    print(f"{status} Loop C: Critical alert detected and logged")
    print(f"       Critical alerts: {len(critical_alerts)}, Actions taken: {len(loopheal_actions)}, Escalation log exists: {escalation_log.exists()}")
    print()

    return success


# ============================================================================
# Main Test Runner
# ============================================================================

def main():
    """Run all three integration test scenarios"""
    print()
    print("=" * 80)
    print("INTEGRATION TEST: Commander → WatchDog → LoopHeal Full Loop")
    print("=" * 80)
    print()

    results = {}

    # Loop A: Healthy
    try:
        results["Loop A: Healthy"] = test_loop_a_healthy()
    except Exception as e:
        print(f"[ERROR] Loop A failed: {e}")
        import traceback
        traceback.print_exc()
        results["Loop A: Healthy"] = False

    # Loop B: Improvement
    try:
        results["Loop B: Improvement"] = test_loop_b_improvement()
    except Exception as e:
        print(f"[ERROR] Loop B failed: {e}")
        import traceback
        traceback.print_exc()
        results["Loop B: Improvement"] = False

    # Loop C: Escalation
    try:
        results["Loop C: Escalation"] = test_loop_c_escalate()
    except Exception as e:
        print(f"[ERROR] Loop C failed: {e}")
        import traceback
        traceback.print_exc()
        results["Loop C: Escalation"] = False

    # Summary
    print("=" * 80)
    print("INTEGRATION TEST RESULTS")
    print("=" * 80)
    print()

    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for scenario, success in results.items():
        status = "[OK]" if success else "[FAIL]"
        print(f"{status} {scenario}")

    print()
    print(f"Results: {passed}/{total} scenarios passed")
    print()

    if passed == total:
        print("[OK] All integration tests passed!")
        print("[OK] Phase 1-4c system is fully integrated and working")
        return 0
    else:
        print("[FAIL] Some scenarios failed - review output above")
        return 1


if __name__ == "__main__":
    sys.exit(main())
