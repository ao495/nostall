"""
Phase 7B Smoke Test - 3件の実行テスト

Purpose: 統合が正常に機能するか確認 (integration check only)
- Hook connection verified
- Recording works without errors
- No decision mutations
- Non-blocking on failures
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from no_stall.phase7b import record_execution_phase7b, get_phase7b_adapter
from scripts.load_phase7_execution_records_v01 import ExecutionRecordLoader


def smoke_test_execution_1():
    """Smoke test 1: Simple execution record."""
    print("\n[SMOKE TEST 1] Simple execution record")
    print("-" * 50)

    exec_id = record_execution_phase7b(
        pattern={"id": "SMOKE_001", "name": "test_pattern_1"},
        recommendation_type="auto_execute",
        confidence=0.85,
        approval_decision="approved",
        approved_by="test_harness",
        executed=True,
        success=True,
        duration_seconds=2.5,
    )

    if exec_id:
        print(f"[OK] Recorded: {exec_id}")
        return True
    else:
        print("[FAIL] Recording failed (non-blocking as expected)")
        return False


def smoke_test_execution_2():
    """Smoke test 2: Execution with degradation."""
    print("\n[SMOKE TEST 2] Execution with degradation")
    print("-" * 50)

    exec_id = record_execution_phase7b(
        pattern={"id": "SMOKE_002", "name": "degraded_pattern"},
        recommendation_type="manual_review",
        confidence=0.60,
        approval_decision="approved",
        approved_by="test_harness",
        executed=True,
        success=True,
        duration_seconds=4.1,
    )

    if exec_id:
        print(f"[OK] Recorded: {exec_id}")
        return True
    else:
        print("[FAIL] Recording failed")
        return False


def smoke_test_execution_3():
    """Smoke test 3: Execution with failure recovery."""
    print("\n[SMOKE TEST 3] Execution with failure + recovery")
    print("-" * 50)

    exec_id = record_execution_phase7b(
        pattern={"id": "SMOKE_003", "name": "recovery_pattern"},
        recommendation_type="escalated",
        confidence=0.45,
        approval_decision="rejected",
        approved_by="test_harness",
        executed=False,
        success=False,
        duration_seconds=1.2,
    )

    if exec_id:
        print(f"[OK] Recorded: {exec_id}")
        return True
    else:
        print("[FAIL] Recording failed")
        return False


def verify_recorded_data():
    """Verify that 3 records were written and valid."""
    print("\n[VERIFICATION] Checking recorded data")
    print("-" * 50)

    loader = ExecutionRecordLoader()
    log_file = Path("no_stall/phase7b/execution_log.jsonl").resolve()
    try:
        records = loader.load_and_validate(str(log_file))
    except FileNotFoundError:
        print(f"[FAIL] execution_log.jsonl not found at {log_file}")
        return False

    print(f"Records loaded: {len(records)}")

    # Check completion criteria
    checks = {
        "execution_ids_recorded": len(records) >= 3,
        "all_records_valid": loader.get_validation_summary()["errors"] == 0,
        "pressure_field_valid": all(
            isinstance(r.get("pressure_score"), (int, float)) or r.get("pressure_score") is None
            for r in records
        ),
        "trust_state_valid": all(
            r.get("trust_state") in {"TRUSTED", "WATCH", "REVIEW", "UNTRUST", None}
            for r in records
        ),
        "no_synthetic_mixed": all(
            not r.get("synthetic", False)
            for r in records
        ),
    }

    print("\nCompletion Criteria:")
    all_pass = True
    for check, result in checks.items():
        status = "PASS" if result else "FAIL"
        print(f"  {check:30} [{status}]")
        if not result:
            all_pass = False

    return all_pass


def print_adapter_status():
    """Print adapter operational status."""
    print("\n[ADAPTER STATUS]")
    print("-" * 50)
    adapter = get_phase7b_adapter()
    status = adapter.get_status()

    for key, value in status.items():
        if isinstance(value, dict):
            print(f"{key}:")
            for k, v in value.items():
                print(f"  {k}: {v}")
        else:
            print(f"{key}: {value}")


def main():
    print("=" * 60)
    print("PHASE 7B SMOKE TEST - Integration Verification")
    print("=" * 60)

    results = []

    # Run 3 smoke tests
    results.append(("Test 1", smoke_test_execution_1()))
    results.append(("Test 2", smoke_test_execution_2()))
    results.append(("Test 3", smoke_test_execution_3()))

    # Verify recorded data
    verify_result = verify_recorded_data()
    results.append(("Data Verification", verify_result))

    # Print adapter status
    print_adapter_status()

    # Summary
    print("\n" + "=" * 60)
    print("SMOKE TEST SUMMARY")
    print("=" * 60)

    for test_name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"{test_name:20} [{status}]")

    all_passed = all(r[1] for r in results)

    print("=" * 60)
    if all_passed:
        print("RESULT: ALL CHECKS PASSED - Ready for 7-day collection")
        print("=" * 60)
        return 0
    else:
        print("RESULT: SOME CHECKS FAILED - Review integration")
        print("=" * 60)
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
