"""
phase7c_integration_test_v01.py
Integration tests for Phase 7C Advanced Operational Systems

Tests:
1. Pattern degradation → recovery flow
2. Cascading failure detection (4 stages)
3. Pressure momentum prediction
4. Cross-system interaction (decay + cascade + momentum)
"""
import sys
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Add no_stall to path
sys.path.insert(0, str(Path(__file__).parent / "no_stall"))

from phase7c_pattern_registry_v01 import (
    PatternRecord,
    ExecutionRecord,
    OperationalBaseline,
    TrustStatus,
)
from phase7c_trust_evaluator_v01 import TrustDecayEvaluator, StatusRouter
from phase7c_trust_recovery_v01 import TrustRecoveryEvaluator, RecoveryTracker
from phase7c_cascade_detector_v01 import CascadingFailureDetector, CascadeStage
from phase7c_pressure_momentum_v01 import PressureMomentumAnalyzer


def create_test_pattern(pattern_hash: str = "test_pattern_1") -> PatternRecord:
    """Create a test pattern with baseline"""
    baseline = OperationalBaseline(
        region="B",
        pressure_baseline=0.20,
        pressure_std=0.05,
        variance_baseline=0.08,
        variance_std=0.02,
        variance_spike_threshold=0.18,
        timeout_baseline=0.05,
        timeout_spike_threshold=0.14,
        recovery_latency_baseline=2.0,
        recovery_std=0.5,
    )

    pattern = PatternRecord(
        pattern_hash=pattern_hash,
        operation_name="test_operation",
        created_at=datetime.now(timezone.utc),
        baseline=baseline,
    )
    return pattern


def test_1_degradation_and_recovery():
    """Test 1: Pattern degrades then recovers"""
    print("\n=== Test 1: Degradation and Recovery ===")

    pattern = create_test_pattern("test_degrade_recover")
    evaluator = TrustDecayEvaluator()
    recovery_evaluator = TrustRecoveryEvaluator()
    recovery_tracker = RecoveryTracker()

    # Phase 1: Normal execution (5 executions)
    print("Phase 1: Normal execution")
    for i in range(5):
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=i),
            success=True,
            pressure=0.18,
            variance=0.08,
            timeout=False,
            rollback=False,
            recovery_latency=1.5,
        )
        pattern.add_execution(record)

    decay, signals = evaluator.evaluate_pattern(pattern)
    print(f"  decay_factor={decay:.2f}, status={pattern.trust_status.value}")
    assert pattern.trust_status == TrustStatus.TRUSTED, "Should be TRUSTED"
    assert pattern.can_auto_execute, "Should allow auto-execute"

    # Phase 2: Pressure increases significantly (5 executions)
    print("Phase 2: Pressure increasing")
    for i in range(5):
        pressure = 0.18 + (i + 1) * 0.05  # 0.23, 0.28, 0.33, 0.38, 0.43 (larger jump)
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=5 + i),
            success=True,
            pressure=pressure,
            variance=0.08,
            timeout=False,
            rollback=False,
        )
        pattern.add_execution(record)

    decay, signals = evaluator.evaluate_pattern(pattern)
    print(f"  decay_factor={decay:.2f}, signals={signals.to_list()}")
    print(f"  status={pattern.trust_status.value}")
    assert signals.pressure_increasing, "Should detect pressure_increasing"
    assert pattern.trust_status in [TrustStatus.WATCH, TrustStatus.REVIEW]

    # Phase 3: Stabilize and recover (10 clean executions)
    print("Phase 3: Stabilizing for recovery")
    for i in range(10):
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=10 + i),
            success=True,
            pressure=0.22,  # Stabilized
            variance=0.08,
            timeout=False,
            rollback=False,
        )
        pattern.add_execution(record)

    decay, signals = evaluator.evaluate_pattern(pattern)
    print(f"  Before recovery: decay_factor={decay:.2f}")

    # Apply recovery cycles
    for cycle in range(5):
        recovery_tracker.update_pattern_recovery(pattern)
        print(f"  Recovery cycle {cycle + 1}: decay_factor={pattern.decay_factor:.2f}, progress={pattern.recovery_progress:.1%}")

        if pattern.decay_factor >= 0.99:
            break

    print(f"  Final status: {pattern.trust_status.value}")
    assert pattern.decay_factor > 0.85, "Should have recovered"

    print("OK Test 1 passed")


def test_2_cascading_failure():
    """Test 2: Detect cascading failure progression"""
    print("\n=== Test 2: Cascading Failure Detection ===")

    pattern = create_test_pattern("test_cascade")
    detector = CascadingFailureDetector()

    # Stage 0: Healthy
    print("Stage 0: Healthy")
    for i in range(5):
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=i),
            success=True,
            pressure=0.18,
            variance=0.08,
            timeout=False,
            rollback=False,
        )
        pattern.add_execution(record)

    stage, reason = detector.detect_cascade_stage(pattern)
    print(f"  stage={stage.name}")
    assert stage == CascadeStage.HEALTHY

    # Stage 1: Variance spike
    print("Stage 1: Variance increasing")
    for i in range(5):
        variance = 0.08 + (i + 1) * 0.01  # Increasing
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=5 + i),
            success=True,
            pressure=0.20,
            variance=variance,
            timeout=False,
            rollback=False,
        )
        pattern.add_execution(record)

    stage, reason = detector.detect_cascade_stage(pattern)
    print(f"  stage={stage.name}, reason={reason}")
    assert stage == CascadeStage.STAGE_1_VARIANCE

    # Stage 2: Retry frequency
    print("Stage 2: Retry frequency increasing")
    for i in range(5):
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=10 + i),
            success=(i % 3 != 0),  # 2/3 success = 33% failure rate
            pressure=0.22,
            variance=0.13,
            timeout=False,
            rollback=False,
        )
        pattern.add_execution(record)

    stage, reason = detector.detect_cascade_stage(pattern)
    print(f"  stage={stage.name}, reason={reason}")
    assert stage == CascadeStage.STAGE_2_RETRY

    # Stage 3: Timeout accumulation
    print("Stage 3: Timeout accumulation")
    for i in range(5):
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=15 + i),
            success=True,
            pressure=0.25,
            variance=0.13,
            timeout=(i >= 2),  # 40% timeout rate
            rollback=False,
        )
        pattern.add_execution(record)

    stage, reason = detector.detect_cascade_stage(pattern)
    print(f"  stage={stage.name}, reason={reason}")
    assert stage == CascadeStage.STAGE_3_TIMEOUT

    # Stage 4: Critical rollback
    print("Stage 4: Rollback cascade (CRITICAL)")
    for i in range(5):
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=20 + i),
            success=False,
            pressure=0.30,
            variance=0.15,
            timeout=True,
            rollback=(i >= 1),  # 80% rollback rate
        )
        pattern.add_execution(record)

    stage, reason = detector.detect_cascade_stage(pattern)
    print(f"  stage={stage.name}, reason={reason}")
    assert stage == CascadeStage.STAGE_4_CRITICAL

    print("✓ Test 2 passed")


def test_3_pressure_momentum():
    """Test 3: Pressure momentum prediction"""
    print("\n=== Test 3: Pressure Momentum Analysis ===")

    pattern = create_test_pattern("test_momentum")
    analyzer = PressureMomentumAnalyzer()

    # Build pressure history: accelerating upward
    print("Building pressure history: steady rise with acceleration")
    pressures = [0.15, 0.17, 0.20, 0.24, 0.29]  # Accelerating!
    for i, p in enumerate(pressures):
        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=i),
            success=True,
            pressure=p,
            variance=0.08,
            timeout=False,
            rollback=False,
        )
        pattern.add_execution(record)

    momentum = analyzer.calculate_momentum(pattern)
    assert momentum is not None
    print(f"  position={momentum.position:.2f}")
    print(f"  velocity={momentum.velocity:.4f}")
    print(f"  acceleration={momentum.acceleration:.4f}")
    print(f"  urgency={momentum.urgency_level}")

    # Predict future
    predictions = analyzer.predict_future_pressure(momentum, steps_ahead=5)
    print(f"  Predictions: {[f'{p:.2f}' for p in predictions]}")

    # Check if will breach critical boundary
    will_breach, steps = analyzer.detect_threshold_breach(
        momentum,
        threshold=0.75,
        steps_ahead=10,
    )
    print(f"  Will breach 0.75 boundary: {will_breach} (in {steps} steps)")

    print("✓ Test 3 passed")


def test_4_integrated_system():
    """Test 4: All systems working together"""
    print("\n=== Test 4: Integrated System (Decay + Cascade + Momentum) ===")

    pattern = create_test_pattern("test_integrated")
    trust_evaluator = TrustDecayEvaluator()
    cascade_detector = CascadingFailureDetector()
    momentum_analyzer = PressureMomentumAnalyzer()

    # Simulate 25 executions with degradation
    print("Simulating 25-step degradation scenario:")
    pressures = []
    for step in range(25):
        # Pressure accelerates upward: 0.18 + step*0.01 + step²*0.001
        p = 0.18 + step * 0.01 + (step ** 2) * 0.001
        pressures.append(min(p, 1.0))

        success = step < 20  # Fails after step 20
        timeout = step >= 15
        rollback = step >= 22

        record = ExecutionRecord(
            timestamp=datetime.now(timezone.utc) + timedelta(minutes=step),
            success=success,
            pressure=pressures[-1],
            variance=0.08 + step * 0.002,
            timeout=timeout,
            rollback=rollback,
        )
        pattern.add_execution(record)

        # Evaluate all systems
        decay, signals = trust_evaluator.evaluate_pattern(pattern)
        cascade_stage, cascade_reason = cascade_detector.detect_cascade_stage(pattern)
        momentum = momentum_analyzer.calculate_momentum(pattern)

        if step % 5 == 0 or cascade_stage != CascadeStage.HEALTHY:
            print(
                f"  Step {step:2d}: P={pressures[-1]:.2f}, "
                f"decay={decay:.2f}, "
                f"cascade={cascade_stage.name[:6]}, "
                f"status={pattern.trust_status.value[:4]}"
            )

    print("\nFinal state:")
    print(f"  Pressure: {pattern.pressure_history[-1]:.2f}")
    print(f"  Decay factor: {pattern.decay_factor:.2f}")
    print(f"  Cascade stage: {CascadingFailureDetector().detect_cascade_stage(pattern)[0].name}")
    print(f"  Trust status: {pattern.trust_status.value}")
    print(f"  Can auto-execute: {pattern.can_auto_execute}")

    # Should have escalated by end
    assert pattern.trust_status in [TrustStatus.REVIEW, TrustStatus.UNTRUST]
    assert not pattern.can_auto_execute

    print("✓ Test 4 passed")


def test_5_routing_decisions():
    """Test 5: Verify routing decisions"""
    print("\n=== Test 5: Routing Decisions ===")

    router = StatusRouter()

    routing_tests = [
        (TrustStatus.TRUSTED, True, False, False),   # auto_execute
        (TrustStatus.WATCH, False, True, False),     # approval
        (TrustStatus.REVIEW, False, True, False),    # approval
        (TrustStatus.UNTRUST, False, False, True),   # escalate
        (TrustStatus.UNKNOWN, False, True, False),   # approval (novel)
    ]

    for status, expect_auto, expect_approval, expect_escalate in routing_tests:
        routing = router.get_routing(status)
        assert routing["auto_execute"] == expect_auto
        assert routing["require_approval"] == expect_approval
        assert routing["escalate"] == expect_escalate
        print(f"  {status.value}: {routing['action']}")

    print("✓ Test 5 passed")


def main():
    print("=" * 60)
    print("Phase 7C Integration Tests")
    print("=" * 60)

    try:
        test_1_degradation_and_recovery()
        test_2_cascading_failure()
        test_3_pressure_momentum()
        test_4_integrated_system()
        test_5_routing_decisions()

        print("\n" + "=" * 60)
        print("All tests PASSED OK")
        print("=" * 60)
        return 0

    except AssertionError as e:
        print(f"\nX Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    except Exception as e:
        print(f"\nX Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
