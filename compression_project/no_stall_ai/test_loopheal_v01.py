#!/usr/bin/env python3
"""
test_loopheal_v01.py - LoopHeal PDCA Automation Tests
Validates strategy selection, parameter proposals, and improvement detection
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timezone
from run_loopheal_v01 import (
    Alert,
    AlertType,
    Strategy,
    Decision,
    select_strategy,
    propose_parameters,
    execute_and_measure,
    decide_action,
    classify_alert_priority,
    DEFAULT_PARAMS,
    check_parameter_limits,
)


# ============================================================================
# Test 1: Strategy Selection for low_success_rate
# ============================================================================

def test_strategy_selection_low_success_rate():
    """Test that low success rate alerts select appropriate strategy"""
    print("[TEST 1] Strategy Selection - low_success_rate")

    alert = Alert(
        alert_type=AlertType.LOW_SUCCESS_RATE.value,
        severity="WARNING",
        message="Success rate degraded",
        threshold=75.0,
        observed_value=70.0
    )

    # Metrics with low latency: should try retry
    metrics_low_latency = [{"latency_ms": 5000}, {"latency_ms": 6000}]
    strategy, reason = select_strategy(alert, metrics_low_latency, {"timeout_sec": 30, "max_retries": 3, "batch_size": 4})

    if strategy == Strategy.INCREASE_RETRY:
        print("  [OK] Low success + low latency → INCREASE_RETRY")
        return True
    else:
        print(f"  [FAIL] Expected INCREASE_RETRY, got {strategy.value}")
        return False


# ============================================================================
# Test 2: Strategy Selection for high_latency
# ============================================================================

def test_strategy_selection_high_latency():
    """Test that high latency alerts select timeout increase"""
    print("[TEST 2] Strategy Selection - high_latency")

    alert = Alert(
        alert_type=AlertType.HIGH_LATENCY.value,
        severity="INFO",
        message="Latency exceeded",
        threshold=12000,
        observed_value=15000
    )

    strategy, reason = select_strategy(alert, [], DEFAULT_PARAMS)

    if strategy == Strategy.INCREASE_TIMEOUT:
        print("  [OK] High latency → INCREASE_TIMEOUT")
        return True
    else:
        print(f"  [FAIL] Expected INCREASE_TIMEOUT, got {strategy.value}")
        return False


# ============================================================================
# Test 3: Strategy Selection for new_error_category
# ============================================================================

def test_strategy_selection_new_error_category():
    """Test that new error types select error-appropriate strategies"""
    print("[TEST 3] Strategy Selection - new_error_category")

    # runtime_error → INCREASE_TIMEOUT
    alert_runtime = Alert(
        alert_type=AlertType.NEW_ERROR_CATEGORY.value,
        severity="WARNING",
        message="New error category detected: runtime_error",
        threshold="Expected: {input_error}",
        observed_value="runtime_error"
    )

    strategy, reason = select_strategy(alert_runtime, [], DEFAULT_PARAMS)
    if strategy != Strategy.INCREASE_TIMEOUT:
        print(f"  [FAIL] runtime_error: expected INCREASE_TIMEOUT, got {strategy.value}")
        return False

    # tool_error → INCREASE_RETRY
    alert_tool = Alert(
        alert_type=AlertType.NEW_ERROR_CATEGORY.value,
        severity="WARNING",
        message="New error category detected: tool_error",
        threshold="Expected: {input_error}",
        observed_value="tool_error"
    )

    strategy, reason = select_strategy(alert_tool, [], DEFAULT_PARAMS)
    if strategy != Strategy.INCREASE_RETRY:
        print(f"  [FAIL] tool_error: expected INCREASE_RETRY, got {strategy.value}")
        return False

    print("  [OK] Error types map to appropriate strategies")
    return True


# ============================================================================
# Test 4: Strategy Selection for consecutive_failures
# ============================================================================

def test_strategy_selection_consecutive_failures():
    """Test that consecutive failures trigger reset strategy"""
    print("[TEST 4] Strategy Selection - consecutive_failures")

    alert = Alert(
        alert_type=AlertType.CONSECUTIVE_FAILURES.value,
        severity="CRITICAL",
        message="2 consecutive runtime_error failures",
        threshold="Max 1",
        observed_value=2
    )

    strategy, reason = select_strategy(alert, [], DEFAULT_PARAMS)

    if strategy == Strategy.RESET_PARAMETERS:
        print("  [OK] Consecutive failures → RESET_PARAMETERS")
        return True
    else:
        print(f"  [FAIL] Expected RESET_PARAMETERS, got {strategy.value}")
        return False


# ============================================================================
# Test 5: Parameter Proposal - Timeout Increase
# ============================================================================

def test_parameter_proposal_timeout():
    """Test that timeout increase proposal is correct"""
    print("[TEST 5] Parameter Proposal - timeout increase")

    current = DEFAULT_PARAMS.copy()
    current["timeout_sec"] = 30

    proposal = propose_parameters(Strategy.INCREASE_TIMEOUT, current)

    if proposal.new_params["timeout_sec"] == 40 and \
       proposal.new_params["max_retries"] == current["max_retries"]:
        print(f"  [OK] Timeout increased from 30 to 40")
        return True
    else:
        print(f"  [FAIL] Expected timeout 40, got {proposal.new_params['timeout_sec']}")
        return False


# ============================================================================
# Test 6: Parameter Proposal - Retry Increase
# ============================================================================

def test_parameter_proposal_retry():
    """Test that retry increase proposal is correct"""
    print("[TEST 6] Parameter Proposal - retry increase")

    current = DEFAULT_PARAMS.copy()
    current["max_retries"] = 3

    proposal = propose_parameters(Strategy.INCREASE_RETRY, current)

    if proposal.new_params["max_retries"] == 4 and \
       proposal.new_params["timeout_sec"] == current["timeout_sec"]:
        print(f"  [OK] Retries increased from 3 to 4")
        return True
    else:
        print(f"  [FAIL] Expected retries 4, got {proposal.new_params['max_retries']}")
        return False


# ============================================================================
# Test 7: Parameter Proposal - Reset
# ============================================================================

def test_parameter_proposal_reset():
    """Test that reset returns to defaults"""
    print("[TEST 7] Parameter Proposal - reset parameters")

    current = {"timeout_sec": 60, "max_retries": 5, "batch_size": 2}

    proposal = propose_parameters(Strategy.RESET_PARAMETERS, current)

    if proposal.new_params == DEFAULT_PARAMS:
        print(f"  [OK] Parameters reset to defaults")
        return True
    else:
        print(f"  [FAIL] Expected {DEFAULT_PARAMS}, got {proposal.new_params}")
        return False


# ============================================================================
# Test 8: Improvement Detection - Success
# ============================================================================

def test_improvement_detection_success():
    """Test improvement detection when success rate improves"""
    print("[TEST 8] Improvement Detection - success rate improvement")

    previous = {"success": False, "latency_ms": 8000}
    new_params = {"timeout_sec": 40, "max_retries": 3, "batch_size": 4}

    # Simulate execution that succeeds
    result, improvements = execute_and_measure("test", new_params, previous)

    # For this test, we'll check the improvement logic directly
    # Simulate: new is success, previous was failure
    from run_loopheal_v01 import ImprovementMetrics

    test_improvements = ImprovementMetrics(
        success_rate_improved=True,  # Was failing, now succeeds
        latency_improved=False,       # Latency may be higher with longer timeout
        no_regression=True,           # But within acceptable range
        overall_improved=True         # Overall improved
    )

    decision = decide_action(test_improvements, Strategy.INCREASE_TIMEOUT)

    if decision == Decision.KEEP_NEW_PARAMS:
        print(f"  [OK] Improvement detected → KEEP_NEW_PARAMS")
        return True
    else:
        print(f"  [FAIL] Expected KEEP_NEW_PARAMS, got {decision.value}")
        return False


# ============================================================================
# Test 9: Improvement Detection - No Improvement
# ============================================================================

def test_improvement_detection_no_improvement():
    """Test improvement detection when no improvement occurs"""
    print("[TEST 9] Improvement Detection - no improvement")

    from run_loopheal_v01 import ImprovementMetrics

    # No improvements
    test_improvements = ImprovementMetrics(
        success_rate_improved=False,
        latency_improved=False,
        no_regression=False,  # Actually got worse
        overall_improved=False
    )

    decision = decide_action(test_improvements, Strategy.INCREASE_TIMEOUT)

    if decision == Decision.TRY_NEXT_STRATEGY:
        print(f"  [OK] No improvement detected → TRY_NEXT_STRATEGY")
        return True
    else:
        print(f"  [FAIL] Expected TRY_NEXT_STRATEGY, got {decision.value}")
        return False


# ============================================================================
# Test 10: Improvement Detection - Partial Improvement
# ============================================================================

def test_improvement_detection_partial():
    """Test improvement detection for partial success"""
    print("[TEST 10] Improvement Detection - partial improvement")

    from run_loopheal_v01 import ImprovementMetrics

    # Partial improvement: latency higher but no major regression
    test_improvements = ImprovementMetrics(
        success_rate_improved=False,
        latency_improved=False,  # Latency increased
        no_regression=True,      # But within 1.5x tolerance
        overall_improved=False
    )

    decision = decide_action(test_improvements, Strategy.INCREASE_TIMEOUT)

    if decision == Decision.ACCEPT_WITH_CAUTION:
        print(f"  [OK] Partial improvement → ACCEPT_WITH_CAUTION")
        return True
    else:
        print(f"  [FAIL] Expected ACCEPT_WITH_CAUTION, got {decision.value}")
        return False


# ============================================================================
# Test 11: Alert Priority Classification
# ============================================================================

def test_alert_priority_classification():
    """Test that alerts are properly prioritized by severity"""
    print("[TEST 11] Alert Priority Classification")

    alerts = [
        Alert("low_success_rate", "INFO", "msg", 75, 70),
        Alert("consecutive_failures", "CRITICAL", "msg", 1, 2),
        Alert("high_latency", "WARNING", "msg", 12000, 15000),
    ]

    prioritized = classify_alert_priority(alerts)

    if prioritized[0].severity == "CRITICAL" and \
       prioritized[1].severity == "WARNING" and \
       prioritized[2].severity == "INFO":
        print("  [OK] Alerts properly prioritized: CRITICAL > WARNING > INFO")
        return True
    else:
        print(f"  [FAIL] Alert priority not correct")
        return False


# ============================================================================
# Test 12: Parameter Bounds Enforcement
# ============================================================================

def test_parameter_bounds_enforcement():
    """Test that parameter bounds are enforced"""
    print("[TEST 12] Parameter Bounds Enforcement")

    # Try to increase timeout beyond max
    current = {"timeout_sec": 115, "max_retries": 3, "batch_size": 4}
    proposal = propose_parameters(Strategy.INCREASE_TIMEOUT, current)

    if proposal.new_params["timeout_sec"] <= 120:
        # Try to increase retries beyond max
        current2 = {"timeout_sec": 30, "max_retries": 9, "batch_size": 4}
        proposal2 = propose_parameters(Strategy.INCREASE_RETRY, current2)

        if proposal2.new_params["max_retries"] <= 10:
            print("  [OK] Parameter bounds enforced")
            return True

    print(f"  [FAIL] Parameter bounds not enforced")
    return False


# ============================================================================
# NEW Tests 13-14: Edge Case Handling
# ============================================================================

def test_parameter_limits_detection():
    """Test that parameters at limits trigger ESCALATE"""
    print("[TEST 13] Parameter Limits Detection - ESCALATE when at max")

    alert = Alert(
        alert_type=AlertType.HIGH_LATENCY.value,
        severity="INFO",
        message="Latency still high",
        threshold=12000,
        observed_value=15000
    )

    # Parameters already at limits
    at_limit_params = {
        "timeout_sec": 120,  # at max
        "max_retries": 3,
        "batch_size": 1,     # at min
    }

    strategy, reason = select_strategy(alert, [], at_limit_params)

    if strategy == Strategy.ESCALATE_HUMAN and reason and "limits" in reason.lower():
        print(f"  [OK] At-limit parameters → ESCALATE_HUMAN")
        print(f"       Reason: {reason}")
        return True
    else:
        print(f"  [FAIL] Expected ESCALATE_HUMAN with limit reason, got {strategy.value}")
        return False


def test_escalate_logging():
    """Test that ESCALATE events are logged"""
    print("[TEST 14] ESCALATE Event Logging")

    from run_loopheal_v01 import setup_escalation_logger, log_escalation
    import os

    alert = Alert(
        alert_type=AlertType.CONSECUTIVE_FAILURES.value,
        severity="CRITICAL",
        message="Multiple failures",
        threshold="Max 1",
        observed_value=3
    )

    logger = setup_escalation_logger()
    log_dir = Path("reports/nostall_os/loopheal")
    log_file = log_dir / "escalations.log"

    # Log an escalation
    log_escalation(alert, "Test escalation for verification", logger)

    # Check if log file was created
    if log_file.exists():
        with open(log_file, "r", encoding="utf-8") as f:
            content = f.read()
            if "ESCALATE_HUMAN" in content and "consecutive_failures" in content:
                print("  [OK] Escalation logged successfully")
                return True

    print(f"  [FAIL] Escalation log not created or incomplete")
    return False


# ============================================================================
# Main Test Runner
# ============================================================================

def main():
    """Run all tests"""
    print("=" * 80)
    print("LoopHeal v01 PDCA Automation Test Suite (with Edge Case Handling)")
    print("=" * 80)
    print()

    tests = [
        test_strategy_selection_low_success_rate,
        test_strategy_selection_high_latency,
        test_strategy_selection_new_error_category,
        test_strategy_selection_consecutive_failures,
        test_parameter_proposal_timeout,
        test_parameter_proposal_retry,
        test_parameter_proposal_reset,
        test_improvement_detection_success,
        test_improvement_detection_no_improvement,
        test_improvement_detection_partial,
        test_alert_priority_classification,
        test_parameter_bounds_enforcement,
        test_parameter_limits_detection,
        test_escalate_logging,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"  [ERROR] {e}")
            import traceback
            traceback.print_exc()
            failed += 1

        print()

    print("=" * 80)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 80)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
