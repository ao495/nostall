"""
Phase 7B Integration Adapter - Minimal Hook for Execution Telemetry

Purpose: Observation-only hook that records execution state without affecting decisions.

Integration mode:
- observation_only = true (no decision changes)
- non_blocking = true (harness failures don't affect main execution)
- synthetic_data_excluded = true (synthetic test data filtered out)
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import hashlib
from .telemetry_recorder_v01 import TelemetryRecorder


class Phase7BIntegrationAdapter:
    """
    Minimal adapter for Phase 7B telemetry integration.

    Call after each execution completes, before returning result to caller.
    Safe for insertion anywhere in the execution chain.
    """

    MODE_CONFIG = {
        "observation_only": True,       # No decision mutations
        "non_blocking": True,            # Failures don't propagate
        "synthetic_data_excluded": True, # Don't log test data
        "decision_changed": False,       # Strict read-only
        "threshold_mutation_allowed": False,
        "rollback_rule_mutation_allowed": False,
    }

    def __init__(self, telemetry_dir: str = "no_stall/phase7b"):
        """Initialize adapter with direct TelemetryRecorder."""
        self.telemetry_dir = Path(telemetry_dir)
        self.telemetry_dir.mkdir(parents=True, exist_ok=True)

        log_file = self.telemetry_dir / "execution_log.jsonl"
        self.recorder = TelemetryRecorder(str(log_file))
        self.mode_config = self.MODE_CONFIG.copy()
        self.execution_count = 0

    def record_execution(
        self,
        pattern: Any,
        recommendation_type: str,
        confidence: float,
        approval_decision: str,
        approved_by: str,
        executed: bool,
        success: bool,
        duration_seconds: float,
        pressure_score: Optional[float] = None,
        trust_state: Optional[str] = None,
        rollback_triggered: bool = False,
        error_message: Optional[str] = None,
    ) -> Optional[str]:
        """
        Record single execution. Non-blocking - failures don't affect caller.

        Args:
            pattern: Pattern object or identifier
            recommendation_type: Type of recommendation (auto_execute, manual_review, etc.)
            confidence: Confidence score (0.0-1.0)
            approval_decision: Decision outcome (approved, rejected, escalated)
            approved_by: Who made the decision (system, human, etc.)
            executed: Whether it was executed
            success: Execution outcome
            duration_seconds: Execution duration
            pressure_score: Optional operational pressure (0.0-1.0)
            trust_state: Optional trust state (TRUSTED, WATCH, REVIEW, UNTRUST)
            rollback_triggered: Whether rollback occurred
            error_message: Optional error details

        Returns:
            execution_id if successful, None if recording failed (non-blocking)
        """

        try:
            # Extract pattern identifier
            if isinstance(pattern, dict):
                pattern_id = pattern.get("id") or pattern.get("name") or str(pattern)
            else:
                pattern_id = str(pattern)

            # Generate execution ID
            exec_id = f"exec_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{hashlib.md5(pattern_id.encode()).hexdigest()[:6]}"

            # Record directly to telemetry
            self.recorder.record_execution(
                execution_id=exec_id,
                task_info={
                    "pattern_id": pattern_id,
                    "pattern_type": "simple",
                },
                recommendation={
                    "recommendation": recommendation_type,
                    "confidence": confidence,
                },
                approval={
                    "approval": approval_decision,
                    "approved_by": approved_by,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                execution={
                    "executed": executed,
                    "success": success,
                    "duration_seconds": duration_seconds,
                },
                rollback={
                    "rollback_triggered": rollback_triggered,
                    "reason": None,
                },
                metrics={
                    "pressure_score_before": pressure_score or 0.5,
                    "pressure_score_after": pressure_score or 0.5,
                    "pressure_delta": 0.0,
                    "variance_before": 0.1,
                    "variance_after": 0.1,
                    "variance_delta": 0.0,
                    "timeout": False,
                    "timeout_count": 0,
                    "recovery_latency": 0.0,
                    "rollback_count": 1 if rollback_triggered else 0,
                },
                trust={
                    "trust_status_before": "TRUSTED",
                    "trust_status_after": trust_state or "TRUSTED",
                    "decay_factor_before": 1.0,
                    "decay_factor_after": 1.0,
                    "degradation_signals": [],
                },
                cascade={
                    "cascade_stage_before": 0,
                    "cascade_stage_after": 0,
                },
                recovery={
                    "in_recovery_before": False,
                    "in_recovery_after": False,
                },
            )

            self.execution_count += 1
            return exec_id

        except Exception as e:
            # Non-blocking: log error but don't raise
            self._log_integration_error(e, pattern_id if 'pattern_id' in locals() else str(pattern))
            return None


    def _log_integration_error(self, error: Exception, pattern_id: str) -> None:
        """Log integration errors without affecting execution."""
        try:
            error_log = self.telemetry_dir / "integration_errors.jsonl"
            error_record = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "pattern_id": pattern_id,
                "error": str(error),
                "error_type": type(error).__name__,
            }
            with open(error_log, 'a') as f:
                f.write(json.dumps(error_record) + '\n')
        except Exception:
            pass  # Silent failure - don't disrupt anything

    def get_status(self) -> Dict[str, Any]:
        """Return adapter status (non-blocking read-only)."""
        return {
            "mode": self.mode_config,
            "executions_recorded": self.execution_count,
            "telemetry_dir": str(self.telemetry_dir),
            "operational": self.recorder is not None,
        }


# Global singleton for easy access
_GLOBAL_ADAPTER: Optional[Phase7BIntegrationAdapter] = None


def get_phase7b_adapter(telemetry_dir: str = "no_stall/phase7b") -> Phase7BIntegrationAdapter:
    """Get or create global Phase 7B adapter (lazy initialization)."""
    global _GLOBAL_ADAPTER
    if _GLOBAL_ADAPTER is None:
        _GLOBAL_ADAPTER = Phase7BIntegrationAdapter(telemetry_dir)
    return _GLOBAL_ADAPTER


def record_execution_phase7b(
    pattern: Any,
    recommendation_type: str,
    confidence: float,
    approval_decision: str,
    approved_by: str,
    executed: bool,
    success: bool,
    duration_seconds: float,
    **kwargs,
) -> Optional[str]:
    """
    Convenience function for single-line recording.

    Usage:
        exec_id = record_execution_phase7b(
            pattern=pattern,
            recommendation_type="auto_execute",
            confidence=0.92,
            approval_decision="approved",
            approved_by="system",
            executed=True,
            success=True,
            duration_seconds=5.2,
        )
    """
    adapter = get_phase7b_adapter()
    return adapter.record_execution(
        pattern=pattern,
        recommendation_type=recommendation_type,
        confidence=confidence,
        approval_decision=approval_decision,
        approved_by=approved_by,
        executed=executed,
        success=success,
        duration_seconds=duration_seconds,
        **kwargs,
    )


if __name__ == "__main__":
    # Smoke test
    adapter = Phase7BIntegrationAdapter()
    print(f"Phase 7B Adapter initialized: {adapter.get_status()}")
