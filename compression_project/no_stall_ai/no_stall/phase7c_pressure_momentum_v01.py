"""
phase7c_pressure_momentum_v01.py
Pressure Momentum Analysis for Phase 7C Adaptive Governance

Advanced System 3: Use acceleration (second derivative) to predict when
system will breach critical thresholds. Intervene before crossing.

Momentum Model:
  Position (P):        current pressure (0.0-1.0)
  Velocity (dP/dt):    first derivative (rate of change)
  Acceleration (d²P/dt²): second derivative (rate of change of change)

Key insight: Acceleration more predictive than position.
  P = 0.50 alone: could be stable or rapidly accelerating
  d²P/dt² > 0: system is accelerating toward failure
"""
from __future__ import annotations

from typing import Optional, List, Tuple, Dict
from dataclasses import dataclass
from datetime import datetime, timezone
import logging
import math

from phase7c_pattern_registry_v01 import PatternRecord

logger = logging.getLogger("phase7c_pressure_momentum")


@dataclass
class MomentumState:
    """Current momentum state of pressure"""
    timestamp: datetime
    position: float          # Current pressure (0.0-1.0)
    velocity: float          # dP/dt (rate of change per step)
    acceleration: float      # d²P/dt² (rate of change of velocity)
    urgency_level: str       # LOW, MEDIUM, HIGH, CRITICAL


class PressureMomentumAnalyzer:
    """
    Analyzes pressure trajectory to predict future degradation.

    Uses calculus-based approach:
    - Position: current state
    - Velocity: how fast it's changing
    - Acceleration: is the change itself accelerating

    Predicts future state: P(t+n) = P + velocity*n + 0.5*acceleration*n²
    """

    # Acceleration thresholds (urgency levels)
    ACCEL_CRITICAL = 0.02      # > 0.02: CRITICAL, ESCALATE IMMEDIATELY
    ACCEL_HIGH = 0.01          # 0.01-0.02: HIGH, REVIEW IMMEDIATELY
    ACCEL_MEDIUM = 0.00        # ~0.00: MEDIUM, MONITOR CLOSELY
    ACCEL_LOW = -0.01          # < -0.01: LOW, RECOVERY IN PROGRESS

    # Pressure thresholds
    PRESSURE_CRITICAL = 0.75   # Beyond critical, must stop
    PRESSURE_BOUNDARY = 0.55   # C-D boundary, requires approval
    PRESSURE_WARNING = 0.40    # Approaching boundary

    # Window for momentum calculation
    MOMENTUM_WINDOW = 5         # Calculate from last N pressure readings

    def __init__(self):
        self.momentum_states: Dict[str, List[MomentumState]] = {}

    def calculate_momentum(self, pattern: PatternRecord) -> Optional[MomentumState]:
        """
        Calculate current momentum (position, velocity, acceleration).

        Returns
        -------
        Optional[MomentumState]
            Momentum state, or None if insufficient history
        """
        if len(pattern.pressure_history) < self.MOMENTUM_WINDOW:
            return None

        # Get recent pressure history
        history = pattern.pressure_history[-self.MOMENTUM_WINDOW:]
        n = len(history)

        # Position: current pressure
        position = history[-1]

        # Velocity: average rate of change (first derivative)
        velocity = self._calculate_velocity(history)

        # Acceleration: rate of change of velocity (second derivative)
        acceleration = self._calculate_acceleration(history)

        # Determine urgency level
        urgency = self._get_urgency_level(acceleration, position)

        state = MomentumState(
            timestamp=datetime.now(timezone.utc),
            position=position,
            velocity=velocity,
            acceleration=acceleration,
            urgency_level=urgency,
        )

        # Track history
        if pattern.pattern_hash not in self.momentum_states:
            self.momentum_states[pattern.pattern_hash] = []
        self.momentum_states[pattern.pattern_hash].append(state)

        return state

    def predict_future_pressure(
        self,
        current_state: MomentumState,
        steps_ahead: int = 5,
    ) -> List[float]:
        """
        Predict future pressure values.

        Uses: P(t+n) = P + velocity*n + 0.5*acceleration*n²

        Parameters
        ----------
        current_state : MomentumState
            Current momentum state
        steps_ahead : int
            Number of steps to predict (default 5)

        Returns
        -------
        List[float]
            Predicted pressure values for next N steps
        """
        predictions = [current_state.position]

        for step in range(1, steps_ahead + 1):
            # Quadratic prediction
            p_next = (
                current_state.position +
                current_state.velocity * step +
                0.5 * current_state.acceleration * (step ** 2)
            )
            # Clamp to valid range
            p_next = max(0.0, min(p_next, 1.0))
            predictions.append(p_next)

        return predictions[1:]  # Skip current position

    def detect_threshold_breach(
        self,
        momentum: MomentumState,
        threshold: float = PRESSURE_CRITICAL,
        steps_ahead: int = 5,
    ) -> Tuple[bool, int]:
        """
        Detect if pressure will breach threshold in near future.

        Returns
        -------
        Tuple[bool, int]
            - will_breach: True if threshold will be crossed
            - steps_to_breach: Steps until breach (-1 if won't breach)
        """
        predictions = self.predict_future_pressure(momentum, steps_ahead)

        for i, p in enumerate(predictions, start=1):
            if p >= threshold:
                return True, i

        return False, -1

    def get_momentum_routing(self, momentum: MomentumState) -> dict:
        """Get execution routing based on momentum"""
        routing_map = {
            "CRITICAL": {
                "action": "ESCALATE_IMMEDIATE",
                "message": f"Pressure accelerating {momentum.acceleration:.4f} - will breach critical boundary",
                "decay_multiplier": 0.80,  # Emergency reduction
            },
            "HIGH": {
                "action": "REVIEW_IMMEDIATE",
                "message": f"Pressure accelerating {momentum.acceleration:.4f} - approaching boundary",
                "decay_multiplier": 0.90,
            },
            "MEDIUM": {
                "action": "MONITOR_CLOSELY",
                "message": f"Pressure increasing {momentum.velocity:.3f}/step - monitor acceleration",
                "decay_multiplier": 1.0,
            },
            "LOW": {
                "action": "RECOVERY_CONTINUING",
                "message": f"Pressure improving {momentum.acceleration:.4f}/step² - recovery in progress",
                "decay_multiplier": 1.05,  # Allow slight bump during recovery
            },
        }

        return routing_map.get(momentum.urgency_level, routing_map["MEDIUM"])

    def _calculate_velocity(self, history: List[float]) -> float:
        """
        Calculate average rate of change (first derivative).

        velocity = (P_last - P_first) / (n - 1)
        """
        if len(history) < 2:
            return 0.0

        return (history[-1] - history[0]) / (len(history) - 1)

    def _calculate_acceleration(self, history: List[float]) -> float:
        """
        Calculate acceleration (second derivative).

        Method: Fit quadratic, extract acceleration coefficient.
        Or use: differences of velocities.
        """
        if len(history) < 3:
            return 0.0

        # Calculate velocities for each step
        velocities = []
        for i in range(1, len(history)):
            v = history[i] - history[i-1]
            velocities.append(v)

        # Calculate acceleration (change in velocity)
        if len(velocities) < 2:
            return 0.0

        # Average change in velocity
        acceleration = sum(
            velocities[i] - velocities[i-1]
            for i in range(1, len(velocities))
        ) / (len(velocities) - 1)

        return acceleration

    def _get_urgency_level(self, acceleration: float, position: float) -> str:
        """Determine urgency level from acceleration and position"""
        if acceleration > self.ACCEL_CRITICAL:
            return "CRITICAL"
        elif acceleration > self.ACCEL_HIGH:
            return "HIGH"
        elif acceleration >= self.ACCEL_MEDIUM:
            return "MEDIUM"
        else:
            return "LOW"


class MomentumMonitor:
    """Monitor momentum across all patterns"""

    def __init__(self):
        self.analyzer = PressureMomentumAnalyzer()

    def update_all_patterns(self, patterns: dict) -> dict:
        """Calculate momentum for all patterns"""
        summary = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "patterns_analyzed": 0,
            "by_urgency": {
                "CRITICAL": [],
                "HIGH": [],
                "MEDIUM": [],
                "LOW": [],
            },
        }

        for pattern in patterns.values():
            momentum = self.analyzer.calculate_momentum(pattern)
            if momentum is None:
                continue

            summary["patterns_analyzed"] += 1
            summary["by_urgency"][momentum.urgency_level].append({
                "hash": pattern.pattern_hash,
                "position": momentum.position,
                "velocity": momentum.velocity,
                "acceleration": momentum.acceleration,
            })

        return summary

    def detect_critical_trajectories(self, patterns: dict) -> List[dict]:
        """Find patterns on critical acceleration trajectory"""
        critical = []

        for pattern in patterns.values():
            momentum = self.analyzer.calculate_momentum(pattern)
            if momentum is None or momentum.urgency_level != "CRITICAL":
                continue

            # Check if will breach critical boundary
            will_breach, steps = self.analyzer.detect_threshold_breach(
                momentum,
                threshold=PressureMomentumAnalyzer.PRESSURE_CRITICAL,
                steps_ahead=5,
            )

            if will_breach:
                critical.append({
                    "pattern_hash": pattern.pattern_hash,
                    "operation_name": pattern.operation_name,
                    "position": momentum.position,
                    "acceleration": momentum.acceleration,
                    "steps_to_breach": steps,
                    "action": "ESCALATE_IMMEDIATE",
                })

        return critical

    def get_momentum_summary(self) -> dict:
        """Get system-wide momentum summary"""
        return {
            "analyzer_config": {
                "momentum_window": PressureMomentumAnalyzer.MOMENTUM_WINDOW,
                "critical_acceleration": PressureMomentumAnalyzer.ACCEL_CRITICAL,
                "high_acceleration": PressureMomentumAnalyzer.ACCEL_HIGH,
                "critical_pressure": PressureMomentumAnalyzer.PRESSURE_CRITICAL,
                "boundary_pressure": PressureMomentumAnalyzer.PRESSURE_BOUNDARY,
            },
        }
