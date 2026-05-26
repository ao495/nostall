"""
phase7c_trust_recovery_v01.py
Trust Recovery Evaluator for Phase 7C Adaptive Governance

Advanced System 1: Enable patterns to gradually recover trust if conditions
stabilize after degradation. Prevents permanent trust loss for transient issues.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
import logging

from phase7c_pattern_registry_v01 import PatternRecord, TrustStatus

logger = logging.getLogger("phase7c_trust_recovery")


class TrustRecoveryEvaluator:
    """
    Evaluates and applies trust recovery for degraded patterns.

    Recovery Model:
    - Pattern must have 10 clean executions (no degradation signals)
    - Incremental restoration: +0.05 decay_factor per cycle
    - Full recovery to decay_factor=1.0 possible
    - Any new degradation signal resets recovery
    """

    # Recovery conditions
    MIN_CLEAN_EXECUTIONS = 10  # Required clean runs before starting recovery
    RECOVERY_INCREMENT = 0.05   # +5% decay_factor per cycle
    RECOVERY_EVALUATION_WINDOW = 10  # Check last N executions

    # Timeline example:
    # Day 1-6: Pattern degraded
    # Day 7-12: 10 clean executions, recovery starts
    # Day 12-17: Recovery cycles, decay_factor gradually increases
    # Day 17+: Full recovery to 1.0

    def __init__(self):
        self.recovery_tracking: dict = {}  # pattern_hash -> recovery_state

    def evaluate_recovery(self, pattern: PatternRecord) -> bool:
        """
        Check if pattern is eligible for recovery.

        Requirements:
        - Last 10 executions without degradation signals
        - No recent rollbacks
        - Pressure trend downward or stable

        Returns
        -------
        bool
            True if pattern can start/continue recovery
        """
        # Need minimum history
        if len(pattern.recent_executions) < self.MIN_CLEAN_EXECUTIONS:
            return False

        # Check last N executions for signals
        recent = pattern.recent_executions[-self.RECOVERY_EVALUATION_WINDOW:]

        # All recent executions must be successful
        if not all(e.success for e in recent):
            return False

        # No recent rollbacks
        if any(e.rollback for e in recent):
            return False

        # No timeouts in recovery window
        if any(e.timeout for e in recent):
            return False

        # Pressure trend should be stable or downward
        if len(pattern.pressure_history) >= 5:
            pressures = pattern.pressure_history[-self.RECOVERY_EVALUATION_WINDOW:]
            trend = self._calculate_trend(pressures)
            # Allow slight upward movement, but not significant
            if trend > 0.05:
                return False

        return True

    def apply_recovery(self, pattern: PatternRecord) -> bool:
        """
        Apply incremental trust recovery if eligible.

        Returns
        -------
        bool
            True if recovery was applied
        """
        if not self.evaluate_recovery(pattern):
            # Reset recovery state if conditions not met
            if pattern.pattern_hash in self.recovery_tracking:
                del self.recovery_tracking[pattern.pattern_hash]
            pattern.in_recovery = False
            return False

        # Start recovery if not already in recovery
        if not pattern.in_recovery:
            pattern.in_recovery = True
            pattern.recovery_start = datetime.now(timezone.utc)
            pattern.recovery_progress = 0.0
            logger.info(f"[Recovery] Starting recovery for {pattern.pattern_hash}")

        # Apply incremental restoration
        old_decay = pattern.decay_factor
        new_decay = min(old_decay + self.RECOVERY_INCREMENT, 1.0)
        pattern.decay_factor = new_decay

        # Calculate progress
        if new_decay == 1.0:
            pattern.recovery_progress = 1.0
            pattern.in_recovery = False
            logger.info(f"[Recovery] Completed recovery for {pattern.pattern_hash}")
            return True

        # Linear progress tracking
        pattern.recovery_progress = (new_decay - 0.70) / (1.0 - 0.70)

        return True

    def reset_recovery_if_signal_detected(self, pattern: PatternRecord) -> None:
        """
        Reset recovery if new degradation signal is detected.

        Recovery is reversible: any new signal stops the recovery.
        """
        if not pattern.in_recovery:
            return

        if pattern.degradation_signals.has_signals():
            logger.warning(
                f"[Recovery] Recovery reset for {pattern.pattern_hash} "
                f"due to: {pattern.degradation_signals.to_list()}"
            )
            pattern.in_recovery = False
            pattern.recovery_progress = 0.0
            pattern.recovery_start = None

    def get_recovery_timeline(self, current_decay: float) -> Tuple[int, float]:
        """
        Estimate cycles to full recovery.

        Parameters
        ----------
        current_decay : float
            Current decay_factor (0.70-1.0)

        Returns
        -------
        Tuple[int, float]
            - cycles_needed: Number of cycles to reach 1.0
            - estimated_days: Estimated time (assuming 1 cycle per day)
        """
        if current_decay >= 1.0:
            return 0, 0.0

        cycles = math.ceil((1.0 - current_decay) / self.RECOVERY_INCREMENT)
        days = cycles * 1.0  # Assuming 1 cycle per day

        return cycles, days

    def _calculate_trend(self, history: list) -> float:
        """Calculate linear trend (slope)"""
        if len(history) < 2:
            return 0.0

        n = len(history)
        x = list(range(n))
        y = history

        x_mean = sum(x) / n
        y_mean = sum(y) / n

        numerator = sum((x[i] - x_mean) * (y[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return 0.0

        return numerator / denominator


class RecoveryTracker:
    """Track recovery progress across patterns"""

    def __init__(self):
        self.evaluator = TrustRecoveryEvaluator()
        self.recovery_stats = {}

    def update_pattern_recovery(self, pattern: PatternRecord) -> dict:
        """Update recovery state and return status"""
        # Reset if new signals detected
        self.evaluator.reset_recovery_if_signal_detected(pattern)

        # Apply recovery if eligible
        applied = self.evaluator.apply_recovery(pattern)

        status = {
            "pattern_hash": pattern.pattern_hash,
            "in_recovery": pattern.in_recovery,
            "decay_factor": pattern.decay_factor,
            "progress": pattern.recovery_progress,
            "applied": applied,
        }

        if pattern.in_recovery:
            cycles, days = self.evaluator.get_recovery_timeline(pattern.decay_factor)
            status["cycles_to_recovery"] = cycles
            status["estimated_days"] = days

        return status

    def get_recovery_summary(self) -> dict:
        """Get system-wide recovery summary"""
        return {
            "total_evaluator_instances": 1,
            "recovery_model": {
                "min_clean_executions": TrustRecoveryEvaluator.MIN_CLEAN_EXECUTIONS,
                "recovery_increment": TrustRecoveryEvaluator.RECOVERY_INCREMENT,
                "evaluation_window": TrustRecoveryEvaluator.RECOVERY_EVALUATION_WINDOW,
            },
        }


# Import at end to avoid circular dependency
import math
