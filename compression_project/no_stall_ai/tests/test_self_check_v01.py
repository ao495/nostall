#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test suite for Self-Check v01 - Decision Engine

Tests the core logic:
  1. Health score calculation (hard caps for critical states)
  2. Anomaly detection (3-stage normalization)
  3. Silent degradation detection
  4. Pattern matching
  5. Decision generation
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.build_control_layer_self_check_v01 import (
    normalize_anomaly,
    detect_anomalies,
    detect_silent_degradation,
    match_patterns,
    calculate_health_score,
    generate_decision,
    score_to_status,
)


class TestAnomalyNormalization:
    """Test 3-stage anomaly normalization."""

    def test_below_threshold(self):
        """Value below threshold = OK (0.0)."""
        assert normalize_anomaly(3, threshold=5) == 0.0

    def test_at_threshold(self):
        """Value at threshold = OK (0.0)."""
        assert normalize_anomaly(5, threshold=5) == 0.0

    def test_above_threshold_below_high(self):
        """Value between threshold and high = WARNING (0.5)."""
        assert normalize_anomaly(7, threshold=5, high_threshold=10) == 0.5

    def test_above_high_threshold(self):
        """Value above high threshold = CRITICAL (1.0)."""
        assert normalize_anomaly(15, threshold=5, high_threshold=10) == 1.0

    def test_default_high_threshold(self):
        """Default high_threshold = 2x threshold."""
        assert normalize_anomaly(6, threshold=5) == 0.5
        assert normalize_anomaly(11, threshold=5) == 1.0


class TestHealthScoreCapping:
    """Test hard caps for critical anomalies."""

    def test_escalation_caps_at_60(self):
        """If escalation_rate > 0, health_score capped at 60."""
        metrics = {
            "escalation_rate": 1,  # ANY escalation
            "repeated_fallback_count": 0,
            "circuit_open_rate": 0,
            "fallback_rate": 0,
            "false_positive_opens": 0,
        }
        anomalies = {
            "escalation_rate": 1.0,
            "repeated_fallback_count": 0.0,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.0,
        }

        score = calculate_health_score(anomalies, metrics)
        assert score == 60

    def test_repeated_fallback_caps_at_40(self):
        """If repeated_fallback_count > 0, health_score capped at 40."""
        metrics = {
            "escalation_rate": 0,
            "repeated_fallback_count": 1,  # ANY breach
            "circuit_open_rate": 0,
            "fallback_rate": 0,
            "false_positive_opens": 0,
        }
        anomalies = {
            "escalation_rate": 0.0,
            "repeated_fallback_count": 0.5,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.0,
        }

        score = calculate_health_score(anomalies, metrics)
        assert score == 40

    def test_no_critical_anomalies(self):
        """No critical anomalies = score > 60."""
        metrics = {
            "escalation_rate": 0,
            "repeated_fallback_count": 0,
            "circuit_open_rate": 0,
            "fallback_rate": 0,
            "false_positive_opens": 0,
        }
        anomalies = {
            "escalation_rate": 0.0,
            "repeated_fallback_count": 0.0,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.0,
        }

        score = calculate_health_score(anomalies, metrics)
        assert score == 100


class TestSilentDegradation:
    """Test silent degradation detection (fallback masking failure)."""

    def test_healthy_operation(self):
        """Operation with low fallback ratio = no masking."""
        logs = [
            {"original_operation": "summarize", "should_execute": True},
            {"original_operation": "summarize", "should_execute": True},
            {"original_operation": "summarize", "should_execute": True},
            {"original_operation": "summarize", "should_execute": True},
            {"original_operation": "summarize", "should_execute": False},
        ]
        # 4 execute, 1 fallback = 20% fallback → OK

        result = detect_silent_degradation(logs)
        assert result["masking_failure"] == False
        assert result["risk_score"] == 0.0

    def test_high_fallback_ratio(self):
        """Operation with 50% fallback = masking failure."""
        logs = []
        # 10 execute, 10 fallback = 50% fallback → HIGH RISK
        for i in range(10):
            logs.append({"original_operation": "summarize", "should_execute": True})
        for i in range(10):
            logs.append({"original_operation": "summarize", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["masking_failure"] == True
        assert result["risk_score"] > 0.3

    def test_minimum_sample_size(self):
        """Operations with < 10 requests ignored."""
        logs = [
            {"original_operation": "rare_op", "should_execute": False},
            {"original_operation": "rare_op", "should_execute": False},
            {"original_operation": "rare_op", "should_execute": True},
        ]
        # Only 3 samples → ignored

        result = detect_silent_degradation(logs)
        assert result["masking_failure"] == False

    def test_multiple_operations(self):
        """Multiple operations tracked separately."""
        logs = []
        # op1: 80% fallback (CRITICAL - enhanced detection)
        for i in range(2):
            logs.append({"original_operation": "op1", "should_execute": True})
        for i in range(8):
            logs.append({"original_operation": "op1", "should_execute": False})

        # op2: 20% fallback (healthy)
        for i in range(8):
            logs.append({"original_operation": "op2", "should_execute": True})
        for i in range(2):
            logs.append({"original_operation": "op2", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["masking_failure"] == True
        # 80% fallback now goes to critical_operations (>70%)
        assert result["critical_severity"] == True
        assert len(result["critical_operations"]) == 1
        assert result["critical_operations"][0]["operation"] == "op1"


class TestAnomalyDetection:
    """Test anomaly detection with 3-stage normalization."""

    def test_all_metrics_ok(self):
        """All metrics within thresholds = all anomalies 0.0."""
        metrics = {
            "circuit_open_rate": 2,  # < 5
            "fallback_rate": 0.02,  # < 0.05
            "escalation_rate": 0,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0.01,  # < 0.05
        }
        logs = []

        anomalies = detect_anomalies(metrics, logs)

        assert anomalies["circuit_open_rate"] == 0.0
        assert anomalies["fallback_rate"] == 0.0
        assert anomalies["escalation_rate"] == 0.0
        assert anomalies["false_positive_opens"] == 0.0

    def test_warning_level_anomalies(self):
        """Metrics between threshold and high = 0.5 anomaly."""
        metrics = {
            "circuit_open_rate": 7,  # 5-10
            "fallback_rate": 0.08,  # 5-15%
            "escalation_rate": 2,  # 1-3
            "repeated_fallback_count": 0,
            "false_positive_opens": 0.10,  # 5-20%
        }
        logs = []

        anomalies = detect_anomalies(metrics, logs)

        assert anomalies["circuit_open_rate"] == 0.5
        assert anomalies["fallback_rate"] == 0.5
        assert anomalies["escalation_rate"] == 0.5
        assert anomalies["false_positive_opens"] == 0.5

    def test_critical_level_anomalies(self):
        """Metrics above high_threshold = 1.0 anomaly."""
        metrics = {
            "circuit_open_rate": 15,  # > 10
            "fallback_rate": 0.25,  # > 15%
            "escalation_rate": 5,  # > 3
            "repeated_fallback_count": 2,  # > 1
            "false_positive_opens": 0.30,  # > 20%
        }
        logs = []

        anomalies = detect_anomalies(metrics, logs)

        assert anomalies["circuit_open_rate"] == 1.0
        assert anomalies["fallback_rate"] == 1.0
        assert anomalies["escalation_rate"] == 1.0
        assert anomalies["repeated_fallback_count"] == 1.0
        assert anomalies["false_positive_opens"] == 1.0


class TestPatternMatching:
    """Test pattern detection from anomalies."""

    def test_escalation_pattern(self):
        """Escalation rate > 0 triggers escalation_fired pattern."""
        anomalies = {
            "escalation_rate": 1.0,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.0,
        }
        metrics = {
            "escalation_rate": 3,  # > 0
            "circuit_open_rate": 2,
            "fallback_rate": 0.02,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0.0,
        }

        patterns = match_patterns(anomalies, metrics)
        assert patterns[0][0] == "escalation_fired"

    def test_silent_degradation_pattern(self):
        """High silent degradation risk triggers pattern."""
        anomalies = {
            "escalation_rate": 0.0,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.5,  # > 0.3
        }
        metrics = {
            "escalation_rate": 0,
            "circuit_open_rate": 2,
            "fallback_rate": 0.02,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0.0,
        }

        patterns = match_patterns(anomalies, metrics)
        assert patterns[0][0] == "silent_degradation"

    def test_circuit_flapping_pattern(self):
        """High false_positive_opens triggers circuit_flapping pattern."""
        anomalies = {
            "escalation_rate": 0.0,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "false_positive_opens": 0.5,  # > 0.3
            "silent_degradation_risk": 0.0,
        }
        metrics = {
            "escalation_rate": 0,
            "circuit_open_rate": 8,
            "fallback_rate": 0.02,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0.25,
        }

        patterns = match_patterns(anomalies, metrics)
        assert patterns[0][0] == "circuit_flapping"

    def test_high_fallback_pattern(self):
        """High fallback_rate triggers high_fallback_rate pattern."""
        anomalies = {
            "escalation_rate": 0.0,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.5,  # > 0.3
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.0,
        }
        metrics = {
            "escalation_rate": 0,
            "circuit_open_rate": 2,
            "fallback_rate": 0.10,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0.0,
        }

        patterns = match_patterns(anomalies, metrics)
        assert patterns[0][0] == "high_fallback_rate"

    def test_healthy_pattern(self):
        """All anomalies low = healthy pattern."""
        anomalies = {
            "escalation_rate": 0.0,
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.0,
        }
        metrics = {
            "escalation_rate": 0,
            "circuit_open_rate": 1,
            "fallback_rate": 0.01,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0.0,
        }

        patterns = match_patterns(anomalies, metrics)
        assert patterns[0][0] == "healthy"


class TestScoreToStatus:
    """Test health score to status mapping."""

    def test_healthy_status(self):
        """Score >= 80 = HEALTHY."""
        assert score_to_status(100) == "HEALTHY"
        assert score_to_status(80) == "HEALTHY"

    def test_caution_status(self):
        """70 <= score < 80 = CAUTION."""
        assert score_to_status(75) == "CAUTION"
        assert score_to_status(70) == "CAUTION"

    def test_warning_status(self):
        """50 <= score < 70 = WARNING."""
        assert score_to_status(60) == "WARNING"
        assert score_to_status(50) == "WARNING"

    def test_critical_status(self):
        """20 <= score < 50 = CRITICAL."""
        assert score_to_status(45) == "CRITICAL"
        assert score_to_status(20) == "CRITICAL"

    def test_severe_status(self):
        """score < 20 = SEVERE."""
        assert score_to_status(10) == "SEVERE"
        assert score_to_status(0) == "SEVERE"


class TestDecisionEngine:
    """Test decision generation."""

    def test_continue_decision_healthy(self):
        """Health score >= 70 = continue."""
        patterns = [("healthy", 0.0)]

        decision = generate_decision(80, patterns)
        assert decision["recommendation"] == "continue"

    def test_adjust_decision_warning(self):
        """Health score 50-70 with tuning issues = adjust."""
        patterns = [("circuit_flapping", 0.5)]

        decision = generate_decision(60, patterns)
        assert decision["recommendation"] == "adjust"

    def test_stop_decision_critical(self):
        """Health score < 50 = stop."""
        patterns = [("escalation_fired", 1.0)]

        decision = generate_decision(45, patterns)
        assert decision["recommendation"] == "stop"


def run_all_tests():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("SELF_CHECK_V01 TEST SUITE")
    print("=" * 80 + "\n")

    test_classes = [
        TestAnomalyNormalization,
        TestHealthScoreCapping,
        TestSilentDegradation,
        TestAnomalyDetection,
        TestPatternMatching,
        TestScoreToStatus,
        TestDecisionEngine,
    ]

    passed = 0
    failed = 0

    for test_class in test_classes:
        tester = test_class()
        methods = [m for m in dir(tester) if m.startswith("test_")]

        for method_name in methods:
            try:
                getattr(tester, method_name)()
                print(f"[PASS] {test_class.__name__}.{method_name}")
                passed += 1
            except AssertionError as e:
                print(f"[FAIL] {test_class.__name__}.{method_name}: {str(e)}")
                failed += 1
            except Exception as e:
                print(f"[ERROR] {test_class.__name__}.{method_name}: {e}")
                failed += 1

    print("\n" + "=" * 80)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 80 + "\n")

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
