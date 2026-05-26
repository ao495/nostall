"""
phase7c_cascade_detector_v01.py
Cascading Failure Detection for Phase 7C Adaptive Governance

Advanced System 2: Detect four-stage failure cascades before catastrophic
failure occurs. Each stage is an intervention point.

Cascade Progression:
  Stage 1: Variance spike        → WATCH (early warning)
  Stage 2: Retry frequency up    → REVIEW (system reacting)
  Stage 3: Timeout accumulation  → REVIEW (saturation detected)
  Stage 4: Rollback cascade      → ESCALATE (too late, stop)
"""
from __future__ import annotations

from typing import Optional, List, Tuple
from dataclasses import dataclass
from enum import Enum
from datetime import datetime, timezone
import logging

from phase7c_pattern_registry_v01 import PatternRecord, TrustStatus

logger = logging.getLogger("phase7c_cascade_detector")


class CascadeStage(Enum):
    """Failure cascade stages"""
    HEALTHY = 0
    STAGE_1_VARIANCE = 1      # Variance spike detected
    STAGE_2_RETRY = 2         # Retry frequency increasing
    STAGE_3_TIMEOUT = 3       # Timeout accumulation
    STAGE_4_CRITICAL = 4      # Rollback cascade - critical


@dataclass
class CascadeState:
    """Current cascade state for a pattern"""
    stage: CascadeStage = CascadeStage.HEALTHY
    detection_time: Optional[datetime] = None
    stage_progression: List[CascadeStage] = None  # History of stages

    def __post_init__(self):
        if self.stage_progression is None:
            self.stage_progression = []


class CascadingFailureDetector:
    """
    Detects failure cascades through four observable stages.

    Each stage indicates the system is moving closer to failure, providing
    intervention opportunities at each point.
    """

    # Stage 1: Variance spike (variance increasing > 0.01/step)
    STAGE_1_VARIANCE_TREND_THRESHOLD = 0.01
    STAGE_1_MIN_HISTORY = 5

    # Stage 2: Retry frequency (>15% of executions retry)
    STAGE_2_RETRY_THRESHOLD = 0.15
    STAGE_2_DETECTION_WINDOW = 10

    # Stage 3: Timeout accumulation (>2x baseline or >20% if no baseline)
    STAGE_3_TIMEOUT_MULTIPLIER = 2.0
    STAGE_3_TIMEOUT_ABSOLUTE = 0.20

    # Stage 4: Rollback cascade (>5% rollbacks, CRITICAL)
    STAGE_4_ROLLBACK_THRESHOLD = 0.05

    def __init__(self):
        self.cascade_states: dict = {}  # pattern_hash -> CascadeState

    def detect_cascade_stage(self, pattern: PatternRecord) -> Tuple[CascadeStage, str]:
        """
        Detect current cascade stage.

        Stages are mutually exclusive - only highest stage is returned.

        Returns
        -------
        Tuple[CascadeStage, str]
            - stage: Current cascade stage
            - reason: Description of detection
        """
        # Check stages in reverse order (most critical first)
        if self._is_stage_4_critical(pattern):
            return CascadeStage.STAGE_4_CRITICAL, self._get_stage_4_reason(pattern)

        if self._is_stage_3_timeout(pattern):
            return CascadeStage.STAGE_3_TIMEOUT, self._get_stage_3_reason(pattern)

        if self._is_stage_2_retry(pattern):
            return CascadeStage.STAGE_2_RETRY, self._get_stage_2_reason(pattern)

        if self._is_stage_1_variance(pattern):
            return CascadeStage.STAGE_1_VARIANCE, self._get_stage_1_reason(pattern)

        return CascadeStage.HEALTHY, "no_cascade_detected"

    def _is_stage_1_variance(self, pattern: PatternRecord) -> bool:
        """Variance increasing >= threshold"""
        if len(pattern.variance_history) < self.STAGE_1_MIN_HISTORY:
            return False

        trend = self._calculate_trend(pattern.variance_history[-20:])
        return trend >= self.STAGE_1_VARIANCE_TREND_THRESHOLD

    def _is_stage_2_retry(self, pattern: PatternRecord) -> bool:
        """Retry frequency exceeds threshold"""
        if len(pattern.recent_executions) < self.STAGE_2_DETECTION_WINDOW:
            return False

        recent = pattern.recent_executions[-self.STAGE_2_DETECTION_WINDOW:]

        # Count failed executions (need retry)
        failures = sum(1 for e in recent if not e.success)
        retry_rate = failures / len(recent)

        return retry_rate > self.STAGE_2_RETRY_THRESHOLD

    def _is_stage_3_timeout(self, pattern: PatternRecord) -> bool:
        """Timeout rate exceeds baseline"""
        recent_timeout_rate = pattern.get_recent_timeout_rate(window=10)

        if pattern.baseline:
            threshold = pattern.baseline.timeout_baseline * self.STAGE_3_TIMEOUT_MULTIPLIER
        else:
            threshold = self.STAGE_3_TIMEOUT_ABSOLUTE

        return recent_timeout_rate > threshold

    def _is_stage_4_critical(self, pattern: PatternRecord) -> bool:
        """Rollback rate exceeds critical threshold"""
        recent_rollback_rate = pattern.get_recent_rollback_rate(window=10)
        return recent_rollback_rate > self.STAGE_4_ROLLBACK_THRESHOLD

    def _get_stage_1_reason(self, pattern: PatternRecord) -> str:
        trend = self._calculate_trend(pattern.variance_history[-20:])
        return f"variance_trend={trend:.3f} (threshold={self.STAGE_1_VARIANCE_TREND_THRESHOLD})"

    def _get_stage_2_reason(self, pattern: PatternRecord) -> str:
        recent = pattern.recent_executions[-10:]
        failures = sum(1 for e in recent if not e.success)
        rate = failures / len(recent)
        return f"retry_rate={rate:.1%} (threshold={self.STAGE_2_RETRY_THRESHOLD:.1%})"

    def _get_stage_3_reason(self, pattern: PatternRecord) -> str:
        rate = pattern.get_recent_timeout_rate(window=10)
        if pattern.baseline:
            threshold = pattern.baseline.timeout_baseline * self.STAGE_3_TIMEOUT_MULTIPLIER
        else:
            threshold = self.STAGE_3_TIMEOUT_ABSOLUTE
        return f"timeout_rate={rate:.1%} (threshold={threshold:.1%})"

    def _get_stage_4_reason(self, pattern: PatternRecord) -> str:
        rate = pattern.get_recent_rollback_rate(window=10)
        return f"rollback_rate={rate:.1%} (critical_threshold={self.STAGE_4_ROLLBACK_THRESHOLD:.1%})"

    def update_cascade_state(self, pattern: PatternRecord) -> CascadeState:
        """Update cascade state for pattern"""
        stage, reason = self.detect_cascade_stage(pattern)

        # Get or create cascade state
        if pattern.pattern_hash not in self.cascade_states:
            self.cascade_states[pattern.pattern_hash] = CascadeState()

        state = self.cascade_states[pattern.pattern_hash]

        # Update if stage changed
        if state.stage != stage:
            state.stage = stage
            state.detection_time = datetime.now(timezone.utc)
            state.stage_progression.append(stage)

            if stage != CascadeStage.HEALTHY:
                logger.warning(
                    f"[Cascade] {pattern.pattern_hash} entered {stage.name}: {reason}"
                )

        # Update pattern
        pattern.cascade_stage = stage.value

        return state

    def get_cascade_routing(self, stage: CascadeStage) -> dict:
        """Get execution routing for cascade stage"""
        routing_map = {
            CascadeStage.HEALTHY: {
                "action": "NORMAL",
                "escalate": False,
            },
            CascadeStage.STAGE_1_VARIANCE: {
                "action": "WATCH",
                "escalate": False,
                "message": "Variance increasing - monitor closely",
            },
            CascadeStage.STAGE_2_RETRY: {
                "action": "REVIEW",
                "escalate": False,
                "message": "Retry frequency increasing - system reacting to stress",
            },
            CascadeStage.STAGE_3_TIMEOUT: {
                "action": "REVIEW_URGENT",
                "escalate": False,
                "message": "Timeout accumulation - system saturation detected",
            },
            CascadeStage.STAGE_4_CRITICAL: {
                "action": "ESCALATE_IMMEDIATE",
                "escalate": True,
                "message": "Rollback cascade - stop all auto-execute immediately",
            },
        }

        return routing_map.get(stage, routing_map[CascadeStage.HEALTHY])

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


class CascadeMonitor:
    """Monitor cascade states across all patterns"""

    def __init__(self):
        self.detector = CascadingFailureDetector()
        self.stage_counts = {stage: 0 for stage in CascadeStage}

    def update_all_patterns(self, patterns: dict) -> dict:
        """Update cascade state for all patterns"""
        summary = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "patterns_in_cascade": 0,
            "by_stage": {stage.name: 0 for stage in CascadeStage},
            "critical_patterns": [],
        }

        for pattern in patterns.values():
            state = self.detector.update_cascade_state(pattern)
            summary["by_stage"][state.stage.name] += 1

            if state.stage == CascadeStage.STAGE_4_CRITICAL:
                summary["critical_patterns"].append({
                    "hash": pattern.pattern_hash,
                    "name": pattern.operation_name,
                    "detection_time": state.detection_time.isoformat() if state.detection_time else None,
                })
                summary["patterns_in_cascade"] += 1

        return summary

    def get_cascade_summary(self) -> dict:
        """Get system-wide cascade summary"""
        return {
            "detector_config": {
                "stage_1_variance_threshold": CascadingFailureDetector.STAGE_1_VARIANCE_TREND_THRESHOLD,
                "stage_2_retry_threshold": CascadingFailureDetector.STAGE_2_RETRY_THRESHOLD,
                "stage_3_timeout_multiplier": CascadingFailureDetector.STAGE_3_TIMEOUT_MULTIPLIER,
                "stage_4_rollback_threshold": CascadingFailureDetector.STAGE_4_ROLLBACK_THRESHOLD,
            },
        }
