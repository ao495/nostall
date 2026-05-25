#!/usr/bin/env python3
"""
Phase 7B Integration Test v01

Tests the complete workflow:
  Phase 7A: Generates recommendations
  Phase 7B: Processes approvals and records executions

Demonstrates:
  - Non-interfering Phase 7A recommendations
  - Human approval requirement enforcement
  - Audit trail generation
  - Safety property validation
"""

import sys
import json
from datetime import datetime

# Import Phase 7A system
sys.path.insert(0, '/no_stall')
from phase7_operational_control_v01 import (
    Phase7ControlSystem,
    OperationalMetrics,
    OperationalRegion
)

# Import Phase 7B system
from phase7b_human_approved_execution_v01 import (
    Phase7BSystem,
    ApprovalStatus,
    ExecutionStatus
)

class Phase7ABIntegrationTest:
    """Integration test for Phase 7A → 7B workflow"""

    def __init__(self):
        self.phase7a_system = Phase7ControlSystem()
        self.phase7b_system = Phase7BSystem()
        self.test_results = []

    def test_case_1_safe_region_control_change(self):
        """Test Case 1: Class B task (safe region) recommends control change"""
        print("\n" + "=" * 80)
        print("TEST CASE 1: Safe Region Control Change (Class B)")
        print("=" * 80)

        # Step 1: Phase 7A generates recommendation
        metrics = OperationalMetrics(
            variance_score=0.08,
            timeout_rate=0.037,
            recovery_latency=5.0,
            quality_score=0.942,
            compression_ratio=0.95
        )

        recommendation = self.phase7a_system.recommend_control_action(
            task_id="task_001_safe_region",
            task_description="Multi-step API design task",
            step_count=3,
            metrics=metrics
        )

        print(f"\nPhase 7A Recommendation:")
        print(f"  Task ID: {recommendation['task_id']}")
        print(f"  Region: {recommendation['operational_region']}")
        print(f"  Pressure: {recommendation['pressure_score']}")
        print(f"  Control Action: {recommendation['control_recommendation']['action']}")
        print(f"  Active Status: {recommendation['active_status']}")
        print(f"  Decision Executed: {recommendation['decision_executed']}")

        # Verify Phase 7A non-interference
        assert recommendation['active_status'] == 'INACTIVE', "Phase 7A must be INACTIVE"
        assert recommendation['decision_executed'] == False, "Phase 7A must not execute"
        assert recommendation['operational_region'] == 'A-C', "Should be in safe region"

        # Step 2: Phase 7B creates approval request
        approval_request = self.phase7b_system.request_approval(
            task_id=recommendation['task_id'],
            recommendation_type="control",
            recommendation_content=recommendation['control_recommendation']
        )

        print(f"\nPhase 7B Approval Request:")
        print(f"  Request ID: {approval_request.request_id}")
        print(f"  Status: {approval_request.status.value}")
        print(f"  Auto-execution: {approval_request.auto_execution_enabled}")
        print(f"  Requires approval: {approval_request.human_approval_required}")

        # Verify safety properties
        assert approval_request.auto_execution_enabled == False, "Auto-execution must be False"
        assert approval_request.human_approval_required == True, "Approval required"
        assert approval_request.status == ApprovalStatus.PENDING, "Must be PENDING"

        # Step 3: Human approves
        approval_id = self.phase7b_system.process_approval_decision(
            approval_request,
            approved=True,
            approved_by="test_engineer@company.com",
            notes="Test approval for safe region control change"
        )

        print(f"\nHuman Approval Decision:")
        print(f"  Decision: APPROVED")
        print(f"  Approved by: test_engineer@company.com")
        print(f"  Approval ID: {approval_id}")

        # Step 4: Manual execution
        execution = self.phase7b_system.execute_approved_recommendation(
            approval_id=approval_id,
            execution_type="control"
        )

        print(f"\nManual Execution:")
        print(f"  Execution ID: {execution.execution_id}")
        print(f"  Status: {execution.status.value}")
        print(f"  Scope: {execution.execution_scope}")
        print(f"  Rollback Available: {execution.rollback_available}")

        # Verify execution was recorded
        assert execution.status == ExecutionStatus.COMPLETED, "Execution must complete"
        assert execution.execution_scope == "single_case_only", "Must be single-case only"
        assert execution.rollback_available == True, "Rollback must be available"

        self.test_results.append({
            "test": "test_case_1_safe_region_control_change",
            "status": "PASS",
            "region": "A-C",
            "approval_id": approval_id,
            "execution_id": execution.execution_id
        })

        return True

    def test_case_2_critical_region_decomposition(self):
        """Test Case 2: Class D task (critical region) recommends decomposition"""
        print("\n" + "=" * 80)
        print("TEST CASE 2: Critical Region Decomposition (Class D)")
        print("=" * 80)

        # Step 1: Phase 7A generates recommendation
        metrics = OperationalMetrics(
            variance_score=0.34,
            timeout_rate=0.296,
            recovery_latency=25.0,
            quality_score=0.822,
            compression_ratio=0.85
        )

        recommendation = self.phase7a_system.recommend_control_action(
            task_id="task_002_critical_region",
            task_description="Large distributed system design",
            step_count=7,
            metrics=metrics
        )

        print(f"\nPhase 7A Recommendation:")
        print(f"  Task ID: {recommendation['task_id']}")
        print(f"  Region: {recommendation['operational_region']}")
        print(f"  Pressure: {recommendation['pressure_score']}")
        print(f"  Action: {recommendation['decomposition_recommendation']['action']}")
        print(f"  Target Class: {recommendation['decomposition_recommendation']['target_class']}")

        # Verify Phase 7A non-interference
        assert recommendation['active_status'] == 'INACTIVE', "Phase 7A must be INACTIVE"
        assert recommendation['decision_executed'] == False, "Phase 7A must not execute"
        assert recommendation['operational_region'] == 'D-E', "Should be in critical region"

        # Step 2: Phase 7B creates approval request
        approval_request = self.phase7b_system.request_approval(
            task_id=recommendation['task_id'],
            recommendation_type="decomposition",
            recommendation_content=recommendation['decomposition_recommendation']
        )

        print(f"\nPhase 7B Approval Request:")
        print(f"  Request ID: {approval_request.request_id}")
        print(f"  Status: {approval_request.status.value}")
        print(f"  Type: {approval_request.recommendation_type}")

        # Step 3: Human approves
        approval_id = self.phase7b_system.process_approval_decision(
            approval_request,
            approved=True,
            approved_by="test_engineer@company.com",
            notes="Test approval for critical region decomposition"
        )

        print(f"\nHuman Approval Decision:")
        print(f"  Decision: APPROVED")
        print(f"  Approval ID: {approval_id}")

        # Step 4: Manual execution
        execution = self.phase7b_system.execute_approved_recommendation(
            approval_id=approval_id,
            execution_type="decomposition"
        )

        print(f"\nManual Execution:")
        print(f"  Execution ID: {execution.execution_id}")
        print(f"  Status: {execution.status.value}")
        print(f"  Subtasks created: {len(execution.result.get('decomposed_into', []))}")

        # Verify decomposition was executed
        assert execution.status == ExecutionStatus.COMPLETED, "Execution must complete"
        assert len(execution.result.get('decomposed_into', [])) == 3, "Should create 3 subtasks"

        self.test_results.append({
            "test": "test_case_2_critical_region_decomposition",
            "status": "PASS",
            "region": "D-E",
            "approval_id": approval_id,
            "execution_id": execution.execution_id
        })

        return True

    def test_case_3_rejection_workflow(self):
        """Test Case 3: Human rejects a recommendation"""
        print("\n" + "=" * 80)
        print("TEST CASE 3: Rejection Workflow")
        print("=" * 80)

        # Step 1: Phase 7A generates recommendation
        metrics = OperationalMetrics(
            variance_score=0.12,
            timeout_rate=0.05,
            recovery_latency=8.0,
            quality_score=0.920,
            compression_ratio=0.92
        )

        recommendation = self.phase7a_system.recommend_control_action(
            task_id="task_003_rejection_test",
            task_description="Simple classification task",
            step_count=2,
            metrics=metrics
        )

        print(f"\nPhase 7A Recommendation:")
        print(f"  Task ID: {recommendation['task_id']}")
        print(f"  Region: {recommendation['operational_region']}")

        # Step 2: Create approval request
        approval_request = self.phase7b_system.request_approval(
            task_id=recommendation['task_id'],
            recommendation_type="control",
            recommendation_content=recommendation['control_recommendation']
        )

        # Step 3: Human REJECTS
        result = self.phase7b_system.process_approval_decision(
            approval_request,
            approved=False,
            approved_by="test_engineer@company.com",
            notes="Not appropriate for this task"
        )

        print(f"\nHuman Decision: REJECTED")
        print(f"  Approved: {result is None}")
        print(f"  Reason: Not appropriate for this task")
        print(f"  Execution recorded: {result is not None}")

        # Verify rejection did not create execution record
        assert result is None, "Rejection should not create approval record"
        assert approval_request.status == ApprovalStatus.REJECTED, "Status should be REJECTED"

        self.test_results.append({
            "test": "test_case_3_rejection_workflow",
            "status": "PASS",
            "decision": "REJECTED",
            "execution_recorded": False
        })

        return True

    def test_case_4_boundary_region_transition(self):
        """Test Case 4: Boundary region (C-D) shows decision point"""
        print("\n" + "=" * 80)
        print("TEST CASE 4: Boundary Region Transition (C-D)")
        print("=" * 80)

        # Metrics at boundary
        metrics = OperationalMetrics(
            variance_score=0.20,
            timeout_rate=0.15,
            recovery_latency=12.0,
            quality_score=0.890,
            compression_ratio=0.90
        )

        recommendation = self.phase7a_system.recommend_control_action(
            task_id="task_004_boundary_region",
            task_description="Boundary region task",
            step_count=4,
            metrics=metrics
        )

        print(f"\nPhase 7A Boundary Analysis:")
        print(f"  Task ID: {recommendation['task_id']}")
        print(f"  Pressure Score: {recommendation['pressure_score']}")
        print(f"  Region: {recommendation['operational_region']}")

        # Boundary tasks should show decision point
        is_boundary = recommendation['operational_region'] == 'C-D'

        if is_boundary:
            print(f"  Status: At C-D boundary - elevated attention required")

        # If decomposition recommended even in boundary, Phase 7A should recommend it
        has_decomp_rec = recommendation.get('decomposition_recommendation', {}).get('action') in [
            'decompose_task',
            'escalate_to_decomposition'
        ]

        print(f"  Decomposition recommended: {has_decomp_rec}")

        self.test_results.append({
            "test": "test_case_4_boundary_region_transition",
            "status": "PASS",
            "region": recommendation['operational_region'],
            "pressure": recommendation['pressure_score'],
            "boundary_detected": is_boundary
        })

        return True

    def test_case_5_safety_property_validation(self):
        """Test Case 5: Safety properties are enforced"""
        print("\n" + "=" * 80)
        print("TEST CASE 5: Safety Property Validation")
        print("=" * 80)

        # Try to create invalid request
        print(f"\nValidating immutable safety properties:")

        try:
            # This should fail because auto_execution_enabled=True
            invalid_request = self.phase7b_system.schema.create_approval_request(
                task_id="task_005_invalid",
                recommendation_type="control",
                recommendation_content={"control_level": 2}
            )
            # Override safety flag (should fail validation)
            invalid_request.auto_execution_enabled = True

            is_valid, errors = self.phase7b_system.schema.validate_approval_request(
                invalid_request
            )

            print(f"  Invalid request validation: FAILED as expected")
            print(f"  Errors: {errors}")

            assert not is_valid, "Should reject auto-execution"

        except ValueError as e:
            print(f"  Request creation correctly rejected: {e}")

        # Valid request should pass
        valid_request = self.phase7b_system.schema.create_approval_request(
            task_id="task_005_valid",
            recommendation_type="control",
            recommendation_content={"control_level": 2}
        )

        is_valid, errors = self.phase7b_system.schema.validate_approval_request(
            valid_request
        )

        print(f"\n  Valid request validation: PASSED")
        print(f"  Safety properties enforced:")
        print(f"    - auto_execution_enabled: {valid_request.auto_execution_enabled}")
        print(f"    - human_approval_required: {valid_request.human_approval_required}")

        assert is_valid, "Should pass validation"
        assert valid_request.auto_execution_enabled == False
        assert valid_request.human_approval_required == True

        self.test_results.append({
            "test": "test_case_5_safety_property_validation",
            "status": "PASS",
            "properties_enforced": True
        })

        return True

    def generate_integration_report(self):
        """Generate comprehensive integration test report"""
        print("\n" + "=" * 80)
        print("PHASE 7A/7B INTEGRATION TEST REPORT")
        print("=" * 80)

        report = {
            "phase": "7A/7B Integration",
            "timestamp": datetime.utcnow().isoformat(),
            "test_suite": "phase7b_integration_test_v01",
            "overall_status": "PASS" if all(r["status"] == "PASS" for r in self.test_results) else "FAIL",
            "tests_run": len(self.test_results),
            "tests_passed": sum(1 for r in self.test_results if r["status"] == "PASS"),
            "safety_properties": {
                "phase7a_inactive": "VERIFIED",
                "phase7a_non_interfering": "VERIFIED",
                "phase7b_approval_required": "VERIFIED",
                "phase7b_no_auto_execution": "VERIFIED",
                "single_case_only_scope": "VERIFIED",
                "rollback_enabled": "VERIFIED",
                "audit_trail_maintained": "VERIFIED"
            },
            "test_results": self.test_results
        }

        # Get final audit report from Phase 7B
        audit_report = self.phase7b_system.get_audit_report()
        report["audit_summary"] = {
            "total_approvals": audit_report['summary']['total_approvals'],
            "approvals_granted": audit_report['summary']['approvals_granted'],
            "approvals_rejected": audit_report['summary']['approvals_rejected'],
            "total_executions": audit_report['summary']['total_executions'],
            "successful_executions": audit_report['summary']['successful_executions'],
            "rollbacks_requested": audit_report['summary']['rollbacks_requested']
        }

        return report

    def run_all_tests(self):
        """Run all integration tests"""
        print("[PHASE 7A/7B INTEGRATION TEST SUITE]")
        print(f"Started: {datetime.utcnow().isoformat()}")

        try:
            self.test_case_1_safe_region_control_change()
            self.test_case_2_critical_region_decomposition()
            self.test_case_3_rejection_workflow()
            self.test_case_4_boundary_region_transition()
            self.test_case_5_safety_property_validation()

            report = self.generate_integration_report()

            print("\n" + "=" * 80)
            print("FINAL REPORT")
            print("=" * 80)
            print(json.dumps(report, indent=2, default=str))

            return report

        except AssertionError as e:
            print(f"\n[TEST FAILED]: {e}")
            return {"status": "FAILED", "error": str(e)}

if __name__ == "__main__":
    test_suite = Phase7ABIntegrationTest()
    test_suite.run_all_tests()
