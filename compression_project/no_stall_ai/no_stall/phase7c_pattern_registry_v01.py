"""
phase7c_pattern_registry_v01.py
Extended Pattern Registry for Phase 7C Adaptive Governance

Checkpoint 1: Pattern registry with operational baselines, degradation signals,
and dynamic trust state tracking.
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
import json
import logging

logger = logging.getLogger("phase7c_pattern_registry")


class TrustStatus(Enum):
    """Trust status lifecycle for patterns"""
    TRUSTED = "TRUSTED"          # decay_factor = 1.0, auto-execute enabled
    WATCH = "WATCH"              # decay_factor = 0.92-0.98, monitoring
    REVIEW = "REVIEW"            # decay_factor = 0.85-0.92, requires approval
    UNTRUST = "UNTRUST"          # decay_factor < 0.85, escalated
    UNKNOWN = "UNKNOWN"          # new pattern, no history


@dataclass
class TrustStatusRecord:
    """Record of trust status transition"""
    timestamp: datetime
    status: TrustStatus
    reason: str
    decay_factor: float
    effective_success_rate: float


@dataclass
class ExecutionRecord:
    """Record of a single execution"""
    timestamp: datetime
    success: bool
    pressure: float
    variance: float
    timeout: bool
    rollback: bool
    recovery_latency: Optional[float] = None
    output_length: Optional[int] = None


@dataclass
class OperationalBaseline:
    """Baseline metrics from Phase 6 (or accumulated from Phase 7B)"""
    # From Phase 6 classification (A, B, C, D, E)
    region: str  # "A", "B", "C", "D", or "E"

    # Pressure metrics
    pressure_baseline: float      # Expected normal pressure
    pressure_std: float           # Normal variation

    # Variance metrics
    variance_baseline: float      # Expected output variance
    variance_std: float
    variance_spike_threshold: float  # 2.3x jump = signal

    # Timeout metrics
    timeout_baseline: float       # Expected timeout rate
    timeout_spike_threshold: float   # 2.7x jump = signal

    # Recovery metrics
    recovery_latency_baseline: float  # Expected recovery time
    recovery_std: float


@dataclass
class DegradationSignals:
    """Current degradation signals for the pattern"""
    pressure_increasing: bool = False
    variance_increasing: bool = False
    rollback_frequency_increasing: bool = False
    timeout_rate_increasing: bool = False
    recovery_latency_increasing: bool = False

    def has_signals(self) -> bool:
        """Check if any degradation signals are active"""
        return any([
            self.pressure_increasing,
            self.variance_increasing,
            self.rollback_frequency_increasing,
            self.timeout_rate_increasing,
            self.recovery_latency_increasing,
        ])

    def signal_count(self) -> int:
        """Count active signals"""
        return sum([
            self.pressure_increasing,
            self.variance_increasing,
            self.rollback_frequency_increasing,
            self.timeout_rate_increasing,
            self.recovery_latency_increasing,
        ])

    def to_list(self) -> List[str]:
        """Convert to list of signal names"""
        signals = []
        if self.pressure_increasing:
            signals.append("pressure_increasing")
        if self.variance_increasing:
            signals.append("variance_increasing")
        if self.rollback_frequency_increasing:
            signals.append("rollback_frequency_increasing")
        if self.timeout_rate_increasing:
            signals.append("timeout_rate_increasing")
        if self.recovery_latency_increasing:
            signals.append("recovery_latency_increasing")
        return signals


@dataclass
class PatternRecord:
    """Extended pattern record with Phase 7C trust state"""

    # Basic identification
    pattern_hash: str
    operation_name: str
    created_at: datetime

    # Execution statistics
    execution_count: int = 0
    success_count: int = 0
    rollback_count: int = 0

    @property
    def success_rate(self) -> float:
        """Overall success rate"""
        if self.execution_count == 0:
            return 0.0
        return self.success_count / self.execution_count

    # Operational baselines (from Phase 6 or accumulated)
    baseline: Optional[OperationalBaseline] = None

    # Recent execution history (last 20 runs)
    recent_executions: List[ExecutionRecord] = field(default_factory=list)
    MAX_RECENT = 20

    # Pressure history for trend analysis
    pressure_history: List[float] = field(default_factory=list)
    MAX_HISTORY = 50

    # Variance history
    variance_history: List[float] = field(default_factory=list)

    # Timeout history
    timeout_count_history: List[int] = field(default_factory=list)

    # Rollback history
    rollback_timestamps: List[datetime] = field(default_factory=list)

    # Recovery latency history
    recovery_latency_history: List[float] = field(default_factory=list)

    # Dynamic trust state
    decay_factor: float = 1.0  # 0.70 - 1.0
    effective_success_rate: float = 0.0
    can_auto_execute: bool = False

    # Degradation signals
    degradation_signals: DegradationSignals = field(default_factory=DegradationSignals)

    # Trust status lifecycle
    trust_status: TrustStatus = TrustStatus.UNKNOWN
    trust_status_history: List[TrustStatusRecord] = field(default_factory=list)

    # Trend analysis (linear regression slope)
    pressure_trend: float = 0.0
    variance_trend: float = 0.0
    recovery_latency_trend: float = 0.0

    # Recovery tracking
    in_recovery: bool = False
    recovery_start: Optional[datetime] = None
    recovery_progress: float = 0.0  # 0.0 - 1.0

    # Cascade stage tracking
    cascade_stage: int = 0  # 0=none, 1-4=stage detected

    # Last evaluation
    last_evaluated: Optional[datetime] = None
    last_evaluated_reason: str = ""

    def add_execution(self, record: ExecutionRecord) -> None:
        """Add execution record"""
        self.recent_executions.append(record)
        if len(self.recent_executions) > self.MAX_RECENT:
            self.recent_executions.pop(0)

        self.execution_count += 1
        if record.success:
            self.success_count += 1
        if record.rollback:
            self.rollback_count += 1
            self.rollback_timestamps.append(record.timestamp)

        # Add to histories
        self.pressure_history.append(record.pressure)
        if len(self.pressure_history) > self.MAX_HISTORY:
            self.pressure_history.pop(0)

        self.variance_history.append(record.variance)
        if len(self.variance_history) > self.MAX_HISTORY:
            self.variance_history.pop(0)

        if record.timeout:
            self.timeout_count_history.append(1)
        else:
            self.timeout_count_history.append(0)
        if len(self.timeout_count_history) > self.MAX_HISTORY:
            self.timeout_count_history.pop(0)

        if record.recovery_latency is not None:
            self.recovery_latency_history.append(record.recovery_latency)
            if len(self.recovery_latency_history) > self.MAX_HISTORY:
                self.recovery_latency_history.pop(0)

    def get_recent_timeout_rate(self, window: int = 10) -> float:
        """Get timeout rate in recent window"""
        if not self.recent_executions or len(self.recent_executions) < window:
            return 0.0
        recent = self.recent_executions[-window:]
        timeouts = sum(1 for e in recent if e.timeout)
        return timeouts / len(recent)

    def get_recent_rollback_rate(self, window: int = 10) -> float:
        """Get rollback rate in recent window"""
        if not self.recent_executions or len(self.recent_executions) < window:
            return 0.0
        recent = self.recent_executions[-window:]
        rollbacks = sum(1 for e in recent if e.rollback)
        return rollbacks / len(recent)

    def get_recent_success_rate(self, window: int = 10) -> float:
        """Get success rate in recent window"""
        if not self.recent_executions or len(self.recent_executions) < window:
            return self.success_rate
        recent = self.recent_executions[-window:]
        successes = sum(1 for e in recent if e.success)
        return successes / len(recent)

    def update_trust_status(self, new_status: TrustStatus, reason: str = "") -> None:
        """Update trust status with history"""
        self.trust_status = new_status
        self.effective_success_rate = self.success_rate * self.decay_factor

        record = TrustStatusRecord(
            timestamp=datetime.now(timezone.utc),
            status=new_status,
            reason=reason,
            decay_factor=self.decay_factor,
            effective_success_rate=self.effective_success_rate,
        )
        self.trust_status_history.append(record)


class Phase7CPatternRegistry:
    """Registry managing patterns with Phase 7C operational governance"""

    def __init__(self, storage_path: Optional[str] = None):
        self.patterns: Dict[str, PatternRecord] = {}
        self.storage_path = storage_path
        self._load_if_exists()

    def get_or_create_pattern(
        self,
        pattern_hash: str,
        operation_name: str,
        baseline: Optional[OperationalBaseline] = None,
    ) -> PatternRecord:
        """Get existing pattern or create new one"""
        if pattern_hash in self.patterns:
            return self.patterns[pattern_hash]

        pattern = PatternRecord(
            pattern_hash=pattern_hash,
            operation_name=operation_name,
            created_at=datetime.now(timezone.utc),
            baseline=baseline,
        )
        self.patterns[pattern_hash] = pattern
        return pattern

    def get_pattern(self, pattern_hash: str) -> Optional[PatternRecord]:
        """Get pattern by hash"""
        return self.patterns.get(pattern_hash)

    def list_patterns_by_status(self, status: TrustStatus) -> List[PatternRecord]:
        """List patterns in specific trust status"""
        return [p for p in self.patterns.values() if p.trust_status == status]

    def list_trusted_patterns(self) -> List[PatternRecord]:
        """List patterns that can auto-execute"""
        return [p for p in self.patterns.values() if p.can_auto_execute]

    def list_degrading_patterns(self) -> List[PatternRecord]:
        """List patterns with active degradation signals"""
        return [p for p in self.patterns.values() if p.degradation_signals.has_signals()]

    def list_cascading_patterns(self) -> List[PatternRecord]:
        """List patterns in cascade stages"""
        return [p for p in self.patterns.values() if p.cascade_stage > 0]

    def save_snapshot(self, path: str) -> None:
        """Save registry snapshot to JSON"""
        data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "pattern_count": len(self.patterns),
            "patterns": {},
        }

        for hash_, pattern in self.patterns.items():
            # Serialize with datetime handling
            pattern_dict = asdict(pattern)
            # Convert complex types
            pattern_dict["created_at"] = pattern.created_at.isoformat()
            pattern_dict["baseline"] = asdict(pattern.baseline) if pattern.baseline else None
            pattern_dict["recent_executions"] = [
                {**asdict(e), "timestamp": e.timestamp.isoformat()}
                for e in pattern.recent_executions
            ]
            pattern_dict["rollback_timestamps"] = [
                ts.isoformat() for ts in pattern.rollback_timestamps
            ]
            pattern_dict["trust_status_history"] = [
                {
                    "timestamp": r.timestamp.isoformat(),
                    "status": r.status.value,
                    "reason": r.reason,
                    "decay_factor": r.decay_factor,
                    "effective_success_rate": r.effective_success_rate,
                }
                for r in pattern.trust_status_history
            ]
            pattern_dict["trust_status"] = pattern.trust_status.value
            pattern_dict["last_evaluated"] = pattern.last_evaluated.isoformat() if pattern.last_evaluated else None
            pattern_dict["recovery_start"] = pattern.recovery_start.isoformat() if pattern.recovery_start else None

            data["patterns"][hash_] = pattern_dict

        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        logger.info(f"Saved registry snapshot to {path}")

    def _load_if_exists(self) -> None:
        """Load registry from storage if exists"""
        if not self.storage_path or not os.path.exists(self.storage_path):
            return

        try:
            with open(self.storage_path, "r") as f:
                data = json.load(f)
            logger.info(f"Loaded registry with {len(data.get('patterns', {}))} patterns")
        except Exception as e:
            logger.warning(f"Failed to load registry: {e}")


# Import at end to avoid circular dependency
import os
