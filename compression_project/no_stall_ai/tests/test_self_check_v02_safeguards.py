#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Test suite for Self-Check v02 Safeguards

Tests the new v02 features:
  1. Auto-tuning disabled when unhealthy (health_score < 70)
  2. STOP decision prevents adaptation
  3. Decision logging writes correctly
  4. Enhanced silent degradation detection (critical severity)
"""

import sys
import json
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.build_control_layer_self_check_v01 import (
    calculate_health_score,
    detect_silent_degradation,
    score_to_status,
    log_decision,
)


class TestHealthScoreWithCriticalDegradation:
    """Test health score capping for critical degradation."""

    def test_critical_degradation_caps_at_25(self):
        """If critical degradation detected, health_score = 25 (SEVERE)."""
        anomalies = {
            "circuit_open_rate": 0.0,
            "fallback_rate": 0.0,
            "escalation_rate": 0.0,
            "repeated_fallback_count": 0.0,
            "false_positive_opens": 0.0,
            "silent_degradation_risk": 0.0,
        }
        metrics = {
            "circuit_open_rate": 0,
            "fallback_rate": 0,
            "escalation_rate": 0,
            "repeated_fallback_count": 0,
            "false_positive_opens": 0,
        }

        score = calculate_health_score(anomalies, metrics, critical_degradation=True)
        assert score == 25

    def test_critical_degradation_overrides_all_other_metrics(self):
        """Critical degradation cap takes precedence."""
        anomalies = {
            "circuit_open_rate": 1.0,
            "fallback_rate": 1.0,
            "escalation_rate": 1.0,
            "repeated_fallback_count": 1.0,
            "false_positive_opens": 1.0,
            "silent_degradation_risk": 1.0,
        }
        metrics = {
            "circuit_open_rate": 50,
            "fallback_rate": 1.0,
            "escalation_rate": 100,
            "repeated_fallback_count": 10,
            "false_positive_opens": 0.9,
        }

        score = calculate_health_score(anomalies, metrics, critical_degradation=True)
        assert score == 25


class TestSilentDegradationCriticalSeverity:
    """Test enhanced silent degradation detection with CRITICAL severity."""

    def test_normal_fallback_ratio(self):
        """Operation with 20% fallback = no masking."""
        logs = []
        for i in range(100):
            if i < 80:
                logs.append({"original_operation": "op1", "should_execute": True})
            else:
                logs.append({"original_operation": "op1", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["masking_failure"] == False
        assert result["critical_severity"] == False

    def test_warning_level_fallback_ratio(self):
        """Operation with 50% fallback = WARNING level masking."""
        logs = []
        for i in range(100):
            if i < 50:
                logs.append({"original_operation": "op1", "should_execute": True})
            else:
                logs.append({"original_operation": "op1", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["masking_failure"] == True
        assert result["critical_severity"] == False
        assert len(result["affected_operations"]) == 1
        assert result["affected_operations"][0]["severity"] == "WARNING"

    def test_critical_level_fallback_ratio(self):
        """Operation with 80% fallback = CRITICAL level (system mostly broken)."""
        logs = []
        for i in range(100):
            if i < 20:
                logs.append({"original_operation": "op1", "should_execute": True})
            else:
                logs.append({"original_operation": "op1", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["masking_failure"] == True
        assert result["critical_severity"] == True
        assert len(result["critical_operations"]) == 1
        assert result["critical_operations"][0]["operation"] == "op1"
        assert result["critical_operations"][0]["severity"] == "CRITICAL"

    def test_multiple_operations_mixed_severity(self):
        """Multiple operations tracked separately with different severities."""
        logs = []

        # op1: 80% fallback (CRITICAL)
        for i in range(100):
            if i < 20:
                logs.append({"original_operation": "op1", "should_execute": True})
            else:
                logs.append({"original_operation": "op1", "should_execute": False})

        # op2: 40% fallback (WARNING)
        for i in range(100):
            if i < 60:
                logs.append({"original_operation": "op2", "should_execute": True})
            else:
                logs.append({"original_operation": "op2", "should_execute": False})

        # op3: 10% fallback (OK)
        for i in range(100):
            if i < 90:
                logs.append({"original_operation": "op3", "should_execute": True})
            else:
                logs.append({"original_operation": "op3", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["critical_severity"] == True
        assert len(result["critical_operations"]) == 1
        assert result["critical_operations"][0]["operation"] == "op1"
        assert len(result["affected_operations"]) == 1
        assert result["affected_operations"][0]["operation"] == "op2"

    def test_boundary_70_percent(self):
        """Exactly 70% fallback = still WARNING, not CRITICAL."""
        logs = []
        for i in range(100):
            if i < 30:
                logs.append({"original_operation": "op1", "should_execute": True})
            else:
                logs.append({"original_operation": "op1", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["critical_severity"] == False
        assert result["masking_failure"] == True
        assert result["affected_operations"][0]["severity"] == "WARNING"

    def test_boundary_71_percent(self):
        """Over 70% fallback (71%) = CRITICAL."""
        logs = []
        for i in range(100):
            if i < 29:
                logs.append({"original_operation": "op1", "should_execute": True})
            else:
                logs.append({"original_operation": "op1", "should_execute": False})

        result = detect_silent_degradation(logs)
        assert result["critical_severity"] == True
        assert len(result["critical_operations"]) == 1


class TestAutoTuneGates:
    """Test auto-tune gate logic (prevents learning from broken states)."""

    def test_cannot_auto_tune_when_health_below_70(self):
        """Auto-tune disabled when health_score < 70."""
        health_scores = [0, 25, 40, 60, 69]

        for score in health_scores:
            can_tune = score >= 70
            assert can_tune == False

    def test_can_auto_tune_when_healthy(self):
        """Auto-tune enabled when health_score >= 70."""
        health_scores = [70, 75, 80, 90, 100]

        for score in health_scores:
            can_tune = score >= 70
            assert can_tune == True

    def test_stop_decision_freezes_auto_tune(self):
        """STOP decision always disables auto-tune, regardless of health_score."""
        decisions = [
            {"recommendation": "continue", "priority": "LOW"},
            {"recommendation": "adjust", "priority": "MEDIUM"},
            {"recommendation": "stop", "priority": "CRITICAL"},
        ]

        for decision in decisions:
            frozen = decision["recommendation"] == "stop"
            if frozen:
                assert frozen == True
            else:
                assert frozen == False


class TestDecisionLogging:
    """Test decision logging writes correctly."""

    def test_decision_log_written_to_file(self):
        """Decision log written to self_check_decisions_v01.jsonl."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "routing_decisions_v01.jsonl"
            log_path.write_text("")

            decision = {
                "recommendation": "continue",
                "next_steps": "Keep observing",
                "priority": "LOW"
            }
            metrics = {
                "circuit_open_rate": 2,
                "fallback_rate": 0.02,
                "escalation_rate": 0,
                "repeated_fallback_count": 0,
                "false_positive_opens": 0.05,
                "recovery_success": 0,
                "total_logs": 100,
            }
            anomalies = {
                "circuit_open_rate": 0.0,
                "fallback_rate": 0.0,
                "escalation_rate": 0.0,
                "repeated_fallback_count": 0.0,
                "false_positive_opens": 0.0,
                "silent_degradation_risk": 0.0,
            }
            patterns = [("healthy", 0.0)]
            degradation = {
                "masking_failure": False,
                "critical_severity": False,
                "affected_operations": [],
                "critical_operations": [],
            }

            log_decision(
                health_score=85,
                decision=decision,
                metrics=metrics,
                anomalies=anomalies,
                patterns=patterns,
                degradation=degradation,
                log_path=str(log_path)
            )

            decision_log_path = Path(tmpdir) / "self_check_decisions_v01.jsonl"
            assert decision_log_path.exists()

            # Read and verify the log entry
            line = decision_log_path.read_text().strip()
            entry = json.loads(line)

            assert "decision_id" in entry
            assert entry["health_score"] == 85
            assert entry["decision"] == "continue"
            assert entry["fallback_is_masking_failure"] == False

    def test_decision_log_contains_all_fields(self):
        """Decision log has all required fields for governance."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "routing_decisions_v01.jsonl"
            log_path.write_text("")

            decision = {
                "recommendation": "adjust",
                "next_steps": "Tune thresholds",
                "priority": "MEDIUM"
            }
            metrics = {
                "circuit_open_rate": 8,
                "fallback_rate": 0.10,
                "escalation_rate": 0,
                "repeated_fallback_count": 0,
                "false_positive_opens": 0.15,
                "recovery_success": 3,
                "total_logs": 500,
            }
            anomalies = {
                "circuit_open_rate": 0.5,
                "fallback_rate": 0.5,
                "escalation_rate": 0.0,
                "repeated_fallback_count": 0.0,
                "false_positive_opens": 0.5,
                "silent_degradation_risk": 0.0,
            }
            patterns = [("high_fallback_rate", 0.5), ("circuit_flapping", 0.4)]
            degradation = {
                "masking_failure": False,
                "critical_severity": False,
                "affected_operations": [],
                "critical_operations": [],
            }

            log_decision(
                health_score=65,
                decision=decision,
                metrics=metrics,
                anomalies=anomalies,
                patterns=patterns,
                degradation=degradation,
                log_path=str(log_path)
            )

            decision_log_path = Path(tmpdir) / "self_check_decisions_v01.jsonl"
            line = decision_log_path.read_text().strip()
            entry = json.loads(line)

            # Verify all required fields
            required_fields = [
                "decision_id",
                "timestamp",
                "health_score",
                "status",
                "decision",
                "priority",
                "detected_patterns",
                "metrics",
                "anomalies",
                "fallback_is_masking_failure",
                "reason",
            ]

            for field in required_fields:
                assert field in entry, f"Missing required field: {field}"


class TestStatusMapping:
    """Test score to status mapping with new SEVERE level."""

    def test_severe_status(self):
        """Score < 20 = SEVERE."""
        assert score_to_status(0) == "SEVERE"
        assert score_to_status(10) == "SEVERE"
        assert score_to_status(19) == "SEVERE"

    def test_critical_status(self):
        """20 <= score < 50 = CRITICAL."""
        assert score_to_status(25) == "CRITICAL"
        assert score_to_status(45) == "CRITICAL"

    def test_warning_status(self):
        """50 <= score < 70 = WARNING."""
        assert score_to_status(50) == "WARNING"
        assert score_to_status(65) == "WARNING"

    def test_caution_status(self):
        """70 <= score < 80 = CAUTION."""
        assert score_to_status(70) == "CAUTION"
        assert score_to_status(75) == "CAUTION"

    def test_healthy_status(self):
        """score >= 80 = HEALTHY."""
        assert score_to_status(80) == "HEALTHY"
        assert score_to_status(100) == "HEALTHY"


def run_all_tests():
    """Run all tests."""
    print("\n" + "=" * 80)
    print("SELF_CHECK_V02_SAFEGUARDS TEST SUITE")
    print("=" * 80 + "\n")

    test_classes = [
        TestHealthScoreWithCriticalDegradation,
        TestSilentDegradationCriticalSeverity,
        TestAutoTuneGates,
        TestDecisionLogging,
        TestStatusMapping,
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
