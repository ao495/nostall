"""
Tests for LRI-22 v0.3 Soft-Gate v0.1 Builder

Test Plan:
  1. DRY-RUN (normal system) → GO
  2. Case 1.1 (component floor) → WATCH
  3. Case 1.3 (aggregate) → WATCH
  4. Case 2.1 (confidence boundary) → WATCH
  5. Case 3.2 (multiple stale evidence) → HOLD
  6. Case 4.1 (non-interference violation) → HOLD
  7. Invalid input → rejected to dead_letter

Total: 7 test cases, 6 regression pack + 1 error case
"""

import json
import pytest
from pathlib import Path
from no_stall.soft_gate.soft_gate_v01 import (
    SoftGateV01Builder,
    InputValidator,
    DecisionTransformer,
    ActionExecutor,
    InputContractError,
)


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def builder(tmp_path):
    """Create SoftGateV01Builder with temp audit dir."""
    return SoftGateV01Builder(audit_dir=tmp_path)


@pytest.fixture
def decision_output_dryrun():
    """DRY-RUN: normal system, all gates pass."""
    return {
        "decision": "GO",
        "timestamp": "2026-06-07T09:00:00Z",
        "active_profile": "medium_pressure",
        "gate_results": {
            "evidence_freshness": {"status": "✅ FRESH"},
            "trust_confidence": {"status": "✅ ALL PASS", "aggregate": 0.867},
            "pressure_profile": {"status": "✅ ALL MET"},
            "non_interference": {"status": "✅ ALL VERIFIED"},
        },
        "reasons": [],
        "next_actions": [
            {"description": "Implement soft-gate builder", "owner": "ao495"}
        ],
        "monitoring": {"daily": []},
        "reassessment_date": None,
        "reassessment_criteria": None,
        "decision_rationale": "All gates passed with healthy margins.",
    }


@pytest.fixture
def decision_output_case_1_1():
    """Case 1.1: Component floor (phase7c 0.599 < 0.60) → WATCH."""
    return {
        "decision": "WATCH",
        "timestamp": "2026-06-07T10:15:00Z",
        "active_profile": "medium_pressure",
        "gate_results": {
            "evidence_freshness": {"status": "✅ FRESH"},
            "trust_confidence": {
                "status": "⚠️ COMPONENT BELOW FLOOR",
                "aggregate": 0.7663,
            },
            "pressure_profile": {"status": "✅ ALL MET"},
            "non_interference": {"status": "✅ VERIFIED"},
        },
        "reasons": [
            {
                "metric": "phase7c_correlation (component floor)",
                "threshold": 0.60,
                "actual": 0.599,
                "shortfall": -0.001,
                "interpretation": "Phase 7C weak, below floor",
            }
        ],
        "next_actions": [
            {
                "description": "Refresh Phase 7C trust correlation",
                "owner": "ao495",
            }
        ],
        "monitoring": {"daily": []},
        "reassessment_date": "2026-06-13",
        "reassessment_criteria": ["Phase 7C correlation >= 0.65"],
        "decision_rationale": "Component floor violated.",
    }


@pytest.fixture
def decision_output_case_1_3():
    """Case 1.3: Aggregate below threshold (0.68 < 0.70) → WATCH."""
    return {
        "decision": "WATCH",
        "timestamp": "2026-06-07T10:20:00Z",
        "active_profile": "medium_pressure",
        "gate_results": {
            "evidence_freshness": {"status": "✅ FRESH"},
            "trust_confidence": {"status": "⚠️ AGGREGATE BELOW THRESHOLD"},
            "pressure_profile": {"status": "✅ ALL MET"},
            "non_interference": {"status": "✅ VERIFIED"},
        },
        "reasons": [
            {
                "metric": "trust_aggregate",
                "threshold": 0.70,
                "actual": 0.68,
                "shortfall": -0.02,
                "interpretation": "Aggregate consensus insufficient",
            }
        ],
        "next_actions": [
            {"description": "Analyze trust components", "owner": "ao495"}
        ],
        "monitoring": {"daily": []},
        "reassessment_date": "2026-06-14",
        "reassessment_criteria": ["Trust aggregate >= 0.70"],
        "decision_rationale": "Aggregate below threshold.",
    }


@pytest.fixture
def decision_output_case_2_1():
    """Case 2.1: Confidence boundary (0.799 < 0.80) → WATCH."""
    return {
        "decision": "WATCH",
        "timestamp": "2026-06-07T10:25:00Z",
        "active_profile": "medium_pressure",
        "gate_results": {
            "evidence_freshness": {"status": "✅ FRESH"},
            "trust_confidence": {"status": "✅ ALL PASS"},
            "pressure_profile": {"status": "⚠️ CONFIDENCE FLOOR MARGINAL"},
            "non_interference": {"status": "✅ VERIFIED"},
        },
        "reasons": [
            {
                "metric": "confidence_floor",
                "threshold": 0.80,
                "actual": 0.799,
                "shortfall": -0.001,
                "interpretation": "Confidence margin insufficient",
            }
        ],
        "next_actions": [
            {
                "description": "Run 50-run integration test",
                "owner": "ao495",
            }
        ],
        "monitoring": {"daily": []},
        "reassessment_date": "2026-06-13",
        "reassessment_criteria": ["Confidence >= 0.80"],
        "decision_rationale": "Confidence below pressure profile threshold.",
    }


@pytest.fixture
def decision_output_case_3_2():
    """Case 3.2: Multiple stale evidence (6+ sources) → HOLD."""
    return {
        "decision": "HOLD",
        "timestamp": "2026-06-07T10:30:00Z",
        "active_profile": "medium_pressure",
        "gate_results": {
            "evidence_freshness": {"status": "❌ STALE (6+ sources)"},
            "trust_confidence": {"status": "⚠️ CANNOT TRUST (stale data)"},
            "pressure_profile": {"status": "⚠️ CANNOT EVALUATE"},
            "non_interference": {"status": "✅ VERIFIED"},
        },
        "reasons": [
            {
                "metric": "evidence_freshness",
                "threshold": "all sources <= max_age",
                "actual": "6+ sources > max_age",
                "shortfall": "Multiple sources aged",
                "interpretation": "Evidence collection pipeline failed",
            }
        ],
        "next_actions": [
            {
                "description": "Investigate evidence collection pipeline",
                "owner": "ao495",
            }
        ],
        "monitoring": {"daily": []},
        "reassessment_date": "2026-06-12",
        "reassessment_criteria": ["All evidence sources FRESH"],
        "decision_rationale": "Multiple evidence sources stale. Cannot proceed.",
    }


@pytest.fixture
def decision_output_case_4_1():
    """Case 4.1: Non-interference violation (control-flow drift) → HOLD."""
    return {
        "decision": "HOLD",
        "timestamp": "2026-06-07T10:35:00Z",
        "active_profile": "medium_pressure",
        "gate_results": {
            "evidence_freshness": {"status": "✅ FRESH"},
            "trust_confidence": {"status": "✅ ALL PASS"},
            "pressure_profile": {"status": "✅ ALL MET"},
            "non_interference": {"status": "❌ CRITICAL VIOLATION"},
        },
        "reasons": [
            {
                "metric": "non_interference_verification",
                "threshold": "COMPLETE verification",
                "actual": "PARTIAL + control-flow drift",
                "shortfall": "Complete",
                "interpretation": "Soft-gate modifies baseline behavior",
            }
        ],
        "next_actions": [
            {
                "description": "Complete LRI-21 non-interference verification",
                "owner": "ao495",
            }
        ],
        "monitoring": {"daily": []},
        "reassessment_date": "2026-06-11",
        "reassessment_criteria": ["Non-interference fully verified"],
        "decision_rationale": "Non-interference constraint violated.",
    }


# ============================================================================
# TESTS: HAPPY PATH (VALID INPUTS)
# ============================================================================

class TestSoftGateV01HappyPath:
    """Test valid decision_output inputs."""

    def test_dry_run_go(self, builder, decision_output_dryrun):
        """Test 1: DRY-RUN (normal system) → GO"""
        result = builder.build(decision_output_dryrun)

        assert result["success"] is True
        assert result["decision"] == "GO"
        assert result["action"] == "allow"
        assert result["mode"] == "warn_only"
        assert result["enforcement"] is False

    def test_case_1_1_component_floor(self, builder, decision_output_case_1_1):
        """Test 2: Case 1.1 (component floor) → WATCH"""
        result = builder.build(decision_output_case_1_1)

        assert result["success"] is True
        assert result["decision"] == "WATCH"
        assert result["action"] == "warn"
        assert result["enforcement"] is False

    def test_case_1_3_aggregate(self, builder, decision_output_case_1_3):
        """Test 3: Case 1.3 (aggregate threshold) → WATCH"""
        result = builder.build(decision_output_case_1_3)

        assert result["success"] is True
        assert result["decision"] == "WATCH"
        assert result["action"] == "warn"

    def test_case_2_1_confidence_boundary(self, builder, decision_output_case_2_1):
        """Test 4: Case 2.1 (confidence boundary) → WATCH"""
        result = builder.build(decision_output_case_2_1)

        assert result["success"] is True
        assert result["decision"] == "WATCH"
        assert result["action"] == "warn"

    def test_case_3_2_multiple_stale(self, builder, decision_output_case_3_2):
        """Test 5: Case 3.2 (multiple stale evidence) → HOLD"""
        result = builder.build(decision_output_case_3_2)

        assert result["success"] is True
        assert result["decision"] == "HOLD"
        assert result["action"] == "warn_high"
        assert result["enforcement"] is False  # v0.1: never enforced

    def test_case_4_1_noninterference(self, builder, decision_output_case_4_1):
        """Test 6: Case 4.1 (non-interference violation) → HOLD"""
        result = builder.build(decision_output_case_4_1)

        assert result["success"] is True
        assert result["decision"] == "HOLD"
        assert result["action"] == "warn_high"


# ============================================================================
# TESTS: INVALID INPUTS (ERROR CASES)
# ============================================================================

class TestSoftGateV01InvalidInputs:
    """Test invalid decision_output inputs."""

    def test_missing_required_field(self, builder, decision_output_dryrun):
        """Test 7: Missing required field → rejected"""
        invalid = decision_output_dryrun.copy()
        del invalid["decision"]

        result = builder.build(invalid)

        assert result["success"] is False
        assert "Missing required field" in result["error"]

    def test_invalid_decision_value(self, builder, decision_output_dryrun):
        """Test: Invalid decision value → rejected"""
        invalid = decision_output_dryrun.copy()
        invalid["decision"] = "MAYBE"

        result = builder.build(invalid)

        assert result["success"] is False
        assert "Invalid decision" in result["error"]

    def test_go_with_non_empty_reasons(self, builder, decision_output_dryrun):
        """Test: GO with non-empty reasons → rejected"""
        invalid = decision_output_dryrun.copy()
        invalid["reasons"] = [{"metric": "test", "actual": 0.5}]

        result = builder.build(invalid)

        assert result["success"] is False
        assert "should have empty reasons" in result["error"]

    def test_watch_with_empty_reasons(self, builder, decision_output_case_1_1):
        """Test: WATCH with empty reasons → rejected"""
        invalid = decision_output_case_1_1.copy()
        invalid["reasons"] = []

        result = builder.build(invalid)

        assert result["success"] is False
        assert "non-empty reasons" in result["error"]

    def test_empty_next_actions(self, builder, decision_output_dryrun):
        """Test: Empty next_actions → rejected"""
        invalid = decision_output_dryrun.copy()
        invalid["next_actions"] = []

        result = builder.build(invalid)

        assert result["success"] is False
        assert "next_actions cannot be empty" in result["error"]

    def test_watch_with_null_reassessment(self, builder, decision_output_case_1_1):
        """Test: WATCH with null reassessment_date → rejected"""
        invalid = decision_output_case_1_1.copy()
        invalid["reassessment_date"] = None

        result = builder.build(invalid)

        assert result["success"] is False
        assert "requires non-null reassessment" in result["error"]


# ============================================================================
# TESTS: AUDIT TRAIL
# ============================================================================

class TestSoftGateV01Audit:
    """Test audit trail functionality."""

    def test_audit_file_created_on_success(
        self, tmp_path, decision_output_dryrun
    ):
        """Test: Audit file created on successful execution"""
        builder = SoftGateV01Builder(audit_dir=tmp_path)
        builder.build(decision_output_dryrun)

        audit_file = tmp_path / "decision_output_audit.jsonl"
        assert audit_file.exists()

        # Read and verify audit entry
        with open(audit_file) as f:
            entry = json.loads(f.readline())

        assert entry["decision"] == "GO"
        assert entry["action"] == "allow"
        assert "audit_id" in entry

    def test_dead_letter_file_on_rejection(self, tmp_path, decision_output_dryrun):
        """Test: Dead letter file created on invalid input"""
        builder = SoftGateV01Builder(audit_dir=tmp_path)

        invalid = decision_output_dryrun.copy()
        del invalid["decision"]

        builder.build(invalid)

        dead_letter_file = tmp_path / "decision_output_dead_letter.jsonl"
        assert dead_letter_file.exists()

        # Read and verify dead letter entry
        with open(dead_letter_file) as f:
            entry = json.loads(f.readline())

        assert entry["status"] == "REJECTED"
        assert "error" in entry
        assert "Missing required field" in entry["error"]

    def test_execution_log_accumulates(self, builder, decision_output_dryrun, decision_output_case_1_1):
        """Test: Execution log accumulates multiple entries"""
        builder.build(decision_output_dryrun)
        builder.build(decision_output_case_1_1)

        log = builder.get_execution_log()

        assert len(log) == 2
        assert log[0]["decision"] == "GO"
        assert log[1]["decision"] == "WATCH"


# ============================================================================
# TESTS: REGRESSION PACK (ALL 6 CASES)
# ============================================================================

class TestSoftGateV01RegressionPack:
    """Regression pack: all 6 test cases together."""

    def test_regression_pack_all_cases(self, builder):
        """Test: All 6 regression pack cases pass"""
        test_cases = [
            {
                "name": "DRY-RUN",
                "decision": "GO",
                "expected_action": "allow",
                "output": {
                    "decision": "GO",
                    "timestamp": "2026-06-07T09:00:00Z",
                    "active_profile": "medium_pressure",
                    "gate_results": {
                        "evidence_freshness": {"status": "✅ FRESH"},
                        "trust_confidence": {"status": "✅ ALL PASS"},
                        "pressure_profile": {"status": "✅ ALL MET"},
                        "non_interference": {"status": "✅ ALL VERIFIED"},
                    },
                    "reasons": [],
                    "next_actions": [{"description": "Implement soft-gate"}],
                    "monitoring": {"daily": []},
                    "reassessment_date": None,
                    "reassessment_criteria": None,
                    "decision_rationale": "All gates passed.",
                }
            },
            {
                "name": "Case 1.1 (Component Floor)",
                "decision": "WATCH",
                "expected_action": "warn",
                "output": {
                    "decision": "WATCH",
                    "timestamp": "2026-06-07T10:15:00Z",
                    "active_profile": "medium_pressure",
                    "gate_results": {
                        "evidence_freshness": {"status": "✅ FRESH"},
                        "trust_confidence": {"status": "⚠️ COMPONENT BELOW"},
                        "pressure_profile": {"status": "✅ ALL MET"},
                        "non_interference": {"status": "✅ VERIFIED"},
                    },
                    "reasons": [{"metric": "phase7c", "interpretation": "weak"}],
                    "next_actions": [{"description": "Refresh Phase 7C"}],
                    "monitoring": {"daily": []},
                    "reassessment_date": "2026-06-13",
                    "reassessment_criteria": ["Phase 7C >= 0.65"],
                    "decision_rationale": "Component floor violated.",
                }
            },
            {
                "name": "Case 1.3 (Aggregate)",
                "decision": "WATCH",
                "expected_action": "warn",
                "output": {
                    "decision": "WATCH",
                    "timestamp": "2026-06-07T10:20:00Z",
                    "active_profile": "medium_pressure",
                    "gate_results": {
                        "evidence_freshness": {"status": "✅ FRESH"},
                        "trust_confidence": {"status": "⚠️ AGGREGATE"},
                        "pressure_profile": {"status": "✅ ALL MET"},
                        "non_interference": {"status": "✅ VERIFIED"},
                    },
                    "reasons": [{"metric": "trust_aggregate", "interpretation": "insufficient"}],
                    "next_actions": [{"description": "Analyze components"}],
                    "monitoring": {"daily": []},
                    "reassessment_date": "2026-06-14",
                    "reassessment_criteria": ["Trust >= 0.70"],
                    "decision_rationale": "Aggregate below threshold.",
                }
            },
            {
                "name": "Case 2.1 (Confidence)",
                "decision": "WATCH",
                "expected_action": "warn",
                "output": {
                    "decision": "WATCH",
                    "timestamp": "2026-06-07T10:25:00Z",
                    "active_profile": "medium_pressure",
                    "gate_results": {
                        "evidence_freshness": {"status": "✅ FRESH"},
                        "trust_confidence": {"status": "✅ ALL PASS"},
                        "pressure_profile": {"status": "⚠️ MARGINAL"},
                        "non_interference": {"status": "✅ VERIFIED"},
                    },
                    "reasons": [{"metric": "confidence", "interpretation": "marginal"}],
                    "next_actions": [{"description": "Run integration test"}],
                    "monitoring": {"daily": []},
                    "reassessment_date": "2026-06-13",
                    "reassessment_criteria": ["Confidence >= 0.80"],
                    "decision_rationale": "Confidence below threshold.",
                }
            },
            {
                "name": "Case 3.2 (Stale Evidence)",
                "decision": "HOLD",
                "expected_action": "warn_high",
                "output": {
                    "decision": "HOLD",
                    "timestamp": "2026-06-07T10:30:00Z",
                    "active_profile": "medium_pressure",
                    "gate_results": {
                        "evidence_freshness": {"status": "❌ STALE"},
                        "trust_confidence": {"status": "⚠️ CANNOT TRUST"},
                        "pressure_profile": {"status": "⚠️ CANNOT EVALUATE"},
                        "non_interference": {"status": "✅ VERIFIED"},
                    },
                    "reasons": [{"metric": "evidence_freshness", "interpretation": "pipeline failed"}],
                    "next_actions": [{"description": "Investigate pipeline"}],
                    "monitoring": {"daily": []},
                    "reassessment_date": "2026-06-12",
                    "reassessment_criteria": ["All evidence FRESH"],
                    "decision_rationale": "Multiple sources stale.",
                }
            },
            {
                "name": "Case 4.1 (Non-interference)",
                "decision": "HOLD",
                "expected_action": "warn_high",
                "output": {
                    "decision": "HOLD",
                    "timestamp": "2026-06-07T10:35:00Z",
                    "active_profile": "medium_pressure",
                    "gate_results": {
                        "evidence_freshness": {"status": "✅ FRESH"},
                        "trust_confidence": {"status": "✅ ALL PASS"},
                        "pressure_profile": {"status": "✅ ALL MET"},
                        "non_interference": {"status": "❌ VIOLATION"},
                    },
                    "reasons": [{"metric": "non_interference", "interpretation": "baseline modified"}],
                    "next_actions": [{"description": "Complete LRI-21 verification"}],
                    "monitoring": {"daily": []},
                    "reassessment_date": "2026-06-11",
                    "reassessment_criteria": ["Non-interference verified"],
                    "decision_rationale": "Non-interference constraint violated.",
                }
            },
        ]

        results = []
        for test_case in test_cases:
            result = builder.build(test_case["output"])
            results.append(result)

            # Verify each case
            assert result["success"] is True, f"Failed: {test_case['name']}"
            assert result["decision"] == test_case["decision"]
            assert result["action"] == test_case["expected_action"]
            assert result["enforcement"] is False  # v0.1: never enforced

        # Summary
        assert len(results) == 6
        go_count = sum(1 for r in results if r["decision"] == "GO")
        watch_count = sum(1 for r in results if r["decision"] == "WATCH")
        hold_count = sum(1 for r in results if r["decision"] == "HOLD")

        assert go_count == 1, f"Expected 1 GO, got {go_count}"
        assert watch_count == 3, f"Expected 3 WATCH, got {watch_count}"
        assert hold_count == 2, f"Expected 2 HOLD, got {hold_count}"

        print(f"\n✅ Regression pack complete: 1 GO + 3 WATCH + 2 HOLD")


# ============================================================================
# TESTS: VALIDATOR UNIT TESTS
# ============================================================================

class TestInputValidator:
    """Unit tests for InputValidator."""

    def test_validator_all_required_fields(self, decision_output_dryrun):
        """Test: All required fields present"""
        InputValidator.validate(decision_output_dryrun)  # Should not raise

    def test_validator_missing_field(self, decision_output_dryrun):
        """Test: Missing field raises error"""
        invalid = decision_output_dryrun.copy()
        del invalid["decision"]

        with pytest.raises(InputContractError):
            InputValidator.validate(invalid)


# ============================================================================
# TESTS: TRANSFORMER UNIT TESTS
# ============================================================================

class TestDecisionTransformer:
    """Unit tests for DecisionTransformer."""

    def test_transformer_go(self, decision_output_dryrun):
        """Test: GO transforms to allow"""
        action = DecisionTransformer.transform(decision_output_dryrun)

        assert action["decision"] == "GO"
        assert action["action"] == "allow"
        assert action["log_level"] == "INFO"

    def test_transformer_watch(self, decision_output_case_1_1):
        """Test: WATCH transforms to warn"""
        action = DecisionTransformer.transform(decision_output_case_1_1)

        assert action["decision"] == "WATCH"
        assert action["action"] == "warn"
        assert action["log_level"] == "WARNING"

    def test_transformer_hold(self, decision_output_case_3_2):
        """Test: HOLD transforms to warn_high"""
        action = DecisionTransformer.transform(decision_output_case_3_2)

        assert action["decision"] == "HOLD"
        assert action["action"] == "warn_high"
        assert action["log_level"] == "ERROR"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
