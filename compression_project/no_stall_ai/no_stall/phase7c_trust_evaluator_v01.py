"""
phase7c_trust_evaluator_v01.py
Trust Decay Evaluator for Phase 7C Adaptive Governance

Checkpoint 2: Dynamic trust evaluation with degradation signal detection,
decay factor calculation, and status routing.
"""
from __future__ import annotations

from typing import List, Tuple, Optional
from dataclasses import asdict
from datetime import datetime, timezone, timedelta
import logging
import math

from phase7c_pattern_registry_v01 import (
    PatternRecord,
    TrustStatus,
    DegradationSignals,
)

logger = logging.getLogger("phase7c_trust_evaluator")


class TrustDecayEvaluator:
    """
    Evaluates pattern trust dynamically based on operational signals.

    Implements:
    - Pressure trend detection
    - Variance trend detection
    - Rollback frequency monitoring
    - Timeout rate analysis
    - Decay factor calculation (0.70 - 1.0)
    """

    # Decay multipliers for each signal
    DECAY_MULTIPLIER_PRESSURE_INCREASING = 0.90
    DECAY_MULTIPLIER_VARIANCE_INCREASING = 0.92
    DECAY_MULTIPLIER_ROLLBACK_FREQUENCY = 0.85
    DECAY_MULTIPLIER_TIMEOUT_INCREASING = 0.88
    DECAY_MULTIPLIER_RECOVERY_LATENCY = 0.87

    # Thresholds
    MIN_DECAY_FACTOR = 0.70
    MAX_DECAY_FACTOR = 1.0
    EFFECTIVE_SUCCESS_THRESHOLD = 0.90  # Below this = cannot auto-execute

    # Trend thresholds
    PRESSURE_TREND_THRESHOLD = 0.015  # upward slope
    VARIANCE_TREND_THRESHOLD = 0.005  # upward slope
    RECOVERY_LATENCY_TREND_THRESHOLD = 1.0

    # Frequency thresholds
    ROLLBACK_FREQUENCY_THRESHOLD = 0.05  # >5%
    TIMEOUT_FREQUENCY_MULTIPLIER = 1.5  # >1.5x baseline

    def __init__(self):
        self.recent_evaluations: dict = {}

    def evaluate_pattern(self, pattern: PatternRecord) -> Tuple[float, DegradationSignals]:
        """
        Evaluate pattern and return decay factor and signals.

        Returns
        -------
        Tuple[float, DegradationSignals]
            - decay_factor: 0.70-1.0 multiplier
            - signals: active degradation signals
        """
        signals = DegradationSignals()
        decay_factor = self.MAX_DECAY_FACTOR

        # Need minimum history to evaluate
        if len(pattern.recent_executions) < 2:
            pattern.last_evaluated_reason = "insufficient_history"
            return decay_factor, signals

        # Calculate and update trend values
        if len(pattern.pressure_history) >= 3:
            pattern.pressure_trend = self._calculate_trend(pattern.pressure_history[-10:])
        if len(pattern.variance_history) >= 3:
            pattern.variance_trend = self._calculate_trend(pattern.variance_history[-10:])
        if len(pattern.recovery_latency_history) >= 3:
            pattern.recovery_latency_trend = self._calculate_trend(pattern.recovery_latency_history[-10:])

        # Signal 1: Pressure increasing
        if self._detect_pressure_increasing(pattern):
            signals.pressure_increasing = True
            decay_factor *= self.DECAY_MULTIPLIER_PRESSURE_INCREASING

        # Signal 2: Variance increasing
        if self._detect_variance_increasing(pattern):
            signals.variance_increasing = True
            decay_factor *= self.DECAY_MULTIPLIER_VARIANCE_INCREASING

        # Signal 3: Rollback frequency high
        if self._detect_high_rollback_frequency(pattern):
            signals.rollback_frequency_increasing = True
            decay_factor *= self.DECAY_MULTIPLIER_ROLLBACK_FREQUENCY

        # Signal 4: Timeout rate increasing
        if self._detect_timeout_increasing(pattern):
            signals.timeout_rate_increasing = True
            decay_factor *= self.DECAY_MULTIPLIER_TIMEOUT_INCREASING

        # Signal 5: Recovery latency increasing
        if self._detect_recovery_latency_increasing(pattern):
            signals.recovery_latency_increasing = True
            decay_factor *= self.DECAY_MULTIPLIER_RECOVERY_LATENCY

        # Clamp decay factor
        decay_factor = max(self.MIN_DECAY_FACTOR, min(decay_factor, self.MAX_DECAY_FACTOR))

        # Calculate effective success rate
        effective_rate = pattern.success_rate * decay_factor

        # Determine trust status based on decay factor and signals
        new_status = self._determine_trust_status(decay_factor, signals)

        # Update pattern
        pattern.decay_factor = decay_factor
        pattern.effective_success_rate = effective_rate
        pattern.degradation_signals = signals
        pattern.can_auto_execute = effective_rate >= self.EFFECTIVE_SUCCESS_THRESHOLD

        # Only update if status changed
        if pattern.trust_status != new_status:
            reason = ", ".join(signals.to_list()) if signals.has_signals() else "baseline"
            pattern.update_trust_status(new_status, reason)

        pattern.last_evaluated = datetime.now(timezone.utc)
        pattern.last_evaluated_reason = self._generate_evaluation_reason(pattern, signals)

        return decay_factor, signals

    def _detect_pressure_increasing(self, pattern: PatternRecord) -> bool:
        """Check if pressure is trending upward"""
        if len(pattern.pressure_history) < 5:
            return False

        # Use most recent pressure values for trend
        recent_pressures = pattern.pressure_history[-10:]
        trend = self._calculate_trend(recent_pressures)
        return trend > self.PRESSURE_TREND_THRESHOLD

    def _detect_variance_increasing(self, pattern: PatternRecord) -> bool:
        """Check if variance is trending upward"""
        if len(pattern.variance_history) < 5:
            return False

        trend = self._calculate_trend(pattern.variance_history[-10:])
        return trend >= self.VARIANCE_TREND_THRESHOLD

    def _detect_high_rollback_frequency(self, pattern: PatternRecord) -> bool:
        """Check if rollback frequency exceeds threshold"""
        recent_rate = pattern.get_recent_rollback_rate(window=10)
        return recent_rate > self.ROLLBACK_FREQUENCY_THRESHOLD

    def _detect_timeout_increasing(self, pattern: PatternRecord) -> bool:
        """Check if timeout rate exceeds baseline"""
        if pattern.baseline is None:
            # No baseline, use simple heuristic
            recent_rate = pattern.get_recent_timeout_rate(window=10)
            return recent_rate > 0.10  # >10% timeouts

        recent_rate = pattern.get_recent_timeout_rate(window=10)
        return recent_rate > (pattern.baseline.timeout_baseline * self.TIMEOUT_FREQUENCY_MULTIPLIER)

    def _detect_recovery_latency_increasing(self, pattern: PatternRecord) -> bool:
        """Check if recovery latency is trending upward"""
        if len(pattern.recovery_latency_history) < 5:
            return False

        trend = self._calculate_trend(pattern.recovery_latency_history[-20:])
        return trend > self.RECOVERY_LATENCY_TREND_THRESHOLD

    def _determine_trust_status(self, decay_factor: float, signals: DegradationSignals) -> TrustStatus:
        """Determine trust status from decay factor and signals"""
        if decay_factor < 0.70:
            return TrustStatus.UNTRUST

        signal_count = signals.signal_count()

        if decay_factor >= 0.98 and signal_count == 0:
            return TrustStatus.TRUSTED
        elif decay_factor >= 0.90 and signal_count <= 1:
            return TrustStatus.WATCH
        elif decay_factor >= 0.85:
            return TrustStatus.REVIEW
        elif decay_factor >= 0.70:
            return TrustStatus.REVIEW
        else:
            return TrustStatus.UNTRUST

    def _calculate_trend(self, history: List[float]) -> float:
        """
        Calculate linear regression trend (slope).

        Returns
        -------
        float
            Slope of the trend line (positive = increasing, negative = decreasing)
        """
        if len(history) < 2:
            return 0.0

        n = len(history)
        x = list(range(n))
        y = history

        # Simple linear regression: slope = (n*Σxy - Σx*Σy) / (n*Σx² - (Σx)²)
        x_mean = sum(x) / n
        y_mean = sum(y) / n

        numerator = sum((x[i] - x_mean) * (y[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return 0.0

        slope = numerator / denominator
        return slope

    def _generate_evaluation_reason(self, pattern: PatternRecord, signals: DegradationSignals) -> str:
        """Generate human-readable evaluation reason"""
        parts = [
            f"decay_factor={pattern.decay_factor:.2f}",
            f"effective_rate={pattern.effective_success_rate:.2f}",
        ]

        if signals.has_signals():
            parts.append(f"signals={','.join(signals.to_list())}")

        if pattern.cascade_stage > 0:
            parts.append(f"cascade_stage={pattern.cascade_stage}")

        if pattern.in_recovery:
            parts.append(f"recovery_progress={pattern.recovery_progress:.1%}")

        return " | ".join(parts)


class StatusRouter:
    """Route patterns to execution decisions based on trust status"""

    # Status to routing decision mapping
    ROUTING_MAP = {
        TrustStatus.TRUSTED: {
            "auto_execute": True,
            "require_approval": False,
            "escalate": False,
            "action": "AUTO_EXECUTE",
        },
        TrustStatus.WATCH: {
            "auto_execute": False,
            "require_approval": True,
            "escalate": False,
            "action": "REQUIRE_APPROVAL",
        },
        TrustStatus.REVIEW: {
            "auto_execute": False,
            "require_approval": True,
            "escalate": False,
            "action": "REQUIRE_APPROVAL_INVESTIGATE",
        },
        TrustStatus.UNTRUST: {
            "auto_execute": False,
            "require_approval": False,
            "escalate": True,
            "action": "ESCALATE",
        },
        TrustStatus.UNKNOWN: {
            "auto_execute": False,
            "require_approval": True,
            "escalate": False,
            "action": "REQUIRE_APPROVAL_NOVEL",
        },
    }

    @classmethod
    def get_routing(cls, status: TrustStatus) -> dict:
        """Get routing decision for trust status"""
        return cls.ROUTING_MAP.get(status, cls.ROUTING_MAP[TrustStatus.UNKNOWN])

    @classmethod
    def can_auto_execute(cls, status: TrustStatus) -> bool:
        """Check if pattern can auto-execute"""
        return cls.ROUTING_MAP[status]["auto_execute"]

    @classmethod
    def needs_approval(cls, status: TrustStatus) -> bool:
        """Check if pattern needs approval"""
        return cls.ROUTING_MAP[status]["require_approval"]

    @classmethod
    def should_escalate(cls, status: TrustStatus) -> bool:
        """Check if pattern should be escalated"""
        return cls.ROUTING_MAP[status]["escalate"]
