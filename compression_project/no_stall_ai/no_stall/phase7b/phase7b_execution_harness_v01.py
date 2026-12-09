"""Phase 7B Execution Harness: Reference implementation for telemetry collection.

This harness demonstrates how to integrate Phase 7B telemetry recording
with actual NoStall execution. Use this as a template for your execution loop.
"""

import json
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional, Dict, Any

from no_stall.phase7b import (
    TelemetryRecorder,
    DailyObservationMemo,
    WeeklyOperationalSummary,
    OperationalAuditTracker,
)

logger = logging.getLogger(__name__)


class Phase7BExecutionHarness:
    """Reference implementation for Phase 7B data collection."""

    def __init__(self, base_dir: str = "no_stall/phase7b"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

        self.recorder = TelemetryRecorder(str(self.base_dir / "execution_log.jsonl"))
        self.daily_memo = DailyObservationMemo(str(self.base_dir / "daily_memos"))
        self.weekly_summary = WeeklyOperationalSummary(
            str(self.base_dir / "weekly_summaries")
        )
        self.audit = OperationalAuditTracker(str(self.base_dir / "audit"))

        # Initialize audit tables on first run
        self.audit.init_audit_tables()

    def record_execution(
        self,
        pattern,  # PatternRecord from phase7c_pattern_registry_v01
        recommendation_type: str,  # "auto_execute", "enhanced_control", "escalate"
        confidence: float,
        approval_decision: str,  # "approved", "denied"
        approved_by: str,  # "system", "human"
        executed: bool,
        success: bool,
        duration_seconds: float,
        rollback_triggered: bool = False,
        rollback_reason: Optional[str] = None,
        timeout_occurred: bool = False,
        recovery_latency: float = 0.0,
    ) -> str:
        """
        Record a single execution to telemetry.

        Returns:
            execution_id for tracking
        """
        # Generate execution ID
        exec_id = f"exec_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{pattern.hash[:6]}"

        # Extract pattern state
        pressure_before = (
            pattern.pressure_history[-2]
            if len(pattern.pressure_history) > 1
            else pattern.pressure_history[-1]
        )
        pressure_after = pattern.pressure_history[-1]

        variance_before = (
            pattern.variance_history[-2]
            if len(pattern.variance_history) > 1
            else pattern.variance_history[-1]
        )
        variance_after = pattern.variance_history[-1]

        trust_status_before = (
            pattern.trust_status_history[-2].value
            if len(pattern.trust_status_history) > 1
            else "TRUSTED"
        )
        trust_status_after = pattern.trust_status.value

        decay_factor_before = (
            pattern.decay_factor_history[-2]
            if len(pattern.decay_factor_history) > 1
            else 1.0
        )
        decay_factor_after = pattern.decay_factor

        cascade_stage_before = (
            pattern.cascade_stage_history[-2]
            if len(pattern.cascade_stage_history) > 1
            else 0
        )
        cascade_stage_after = pattern.cascade_stage

        # Record to JSONL
        self.recorder.record_execution(
            execution_id=exec_id,
            task_info={
                "pattern_hash": pattern.hash,
                "task_class": pattern.task_class,
                "operation_name": pattern.operation_name,
            },
            recommendation={
                "recommendation": recommendation_type,
                "confidence": confidence,
            },
            approval={
                "approval": approval_decision,
                "approved_by": approved_by,
                "timestamp": datetime.utcnow().isoformat() + "Z",
            },
            execution={
                "executed": executed,
                "success": success,
                "duration_seconds": duration_seconds,
            },
            rollback={
                "rollback_triggered": rollback_triggered,
                "reason": rollback_reason,
            },
            metrics={
                "pressure_score_before": pressure_before,
                "pressure_score_after": pressure_after,
                "pressure_delta": pressure_after - pressure_before,
                "variance_before": variance_before,
                "variance_after": variance_after,
                "variance_delta": variance_after - variance_before,
                "timeout": timeout_occurred,
                "timeout_count": pattern.timeout_count,
                "recovery_latency": recovery_latency,
                "rollback_count": pattern.rollback_count,
            },
            trust={
                "trust_status_before": trust_status_before,
                "trust_status_after": trust_status_after,
                "decay_factor_before": decay_factor_before,
                "decay_factor_after": decay_factor_after,
                "degradation_signals": [s.name for s in pattern.degradation_signals],
            },
            cascade={
                "cascade_stage_before": cascade_stage_before,
                "cascade_stage_after": cascade_stage_after,
            },
            recovery={
                "in_recovery_before": pattern.was_in_recovery,
                "in_recovery_after": pattern.in_recovery,
            },
        )

        return exec_id

    def generate_daily_memo(self, date_str: Optional[str] = None) -> None:
        """
        Generate daily observation memo.

        This is a TEMPLATE that you should customize based on actual observations.
        """
        if date_str is None:
            date_str = str(date.today())

        executions = self.recorder.get_date_executions(date_str)
        if not executions:
            logger.info(f"No executions found for {date_str}")
            return

        # Analyze today's executions
        observations = self._analyze_observations(executions)
        questions = self._analyze_questions(executions)
        signals_firing = self._analyze_signals(executions)

        self.daily_memo.create_memo(
            date_str=date_str,
            execution_count=len(executions),
            observations=observations,
            questions=questions,
            signals_firing=signals_firing,
        )

    def generate_weekly_summary(self, week_start: Optional[str] = None) -> None:
        """
        Generate weekly operational summary.

        Args:
            week_start: Start date of week (YYYY-MM-DD). If None, computes for current week.
        """
        if week_start is None:
            today = date.today()
            week_start = str(today - __import__("datetime").timedelta(days=today.weekday()))

        # Load executions for the week
        all_executions = self.recorder.load_all_executions()
        week_executions = [
            e
            for e in all_executions
            if e["timestamp"] >= week_start + "T00:00:00Z"
            and e["timestamp"] < datetime.fromisoformat(week_start + "T00:00:00Z")
            .replace(day=datetime.fromisoformat(week_start + "T00:00:00Z").day + 7)
            .isoformat()
            + "Z"
        ]

        if not week_executions:
            logger.info(f"No executions found for week starting {week_start}")
            return

        summary = self.weekly_summary.compute_weekly_summary(week_start, week_executions)

        # Add qualitative observations
        summary["observations"] = self._analyze_weekly_observations(week_executions)

        self.weekly_summary.save_summary(summary, week_start)

    def update_signal_inventory(
        self,
        signal_name: str,
        evidence_level: str,
        notes: str,
        action: str,
    ) -> None:
        """Update signal inventory in audit."""
        self.audit.update_signal_inventory(signal_name, evidence_level, notes, action)

    def update_failure_pattern(
        self,
        pattern_name: str,
        observed: bool,
        phase6_data: Optional[str],
        detection_method: str,
        mitigation: str,
    ) -> None:
        """Update failure pattern in audit."""
        self.audit.update_failure_pattern(
            pattern_name, observed, phase6_data, detection_method, mitigation
        )

    def get_execution_count(self) -> int:
        """Get total executions recorded."""
        return self.recorder.get_execution_count()

    # ============ Private Analysis Methods ============

    def _analyze_observations(self, executions: list[Dict[str, Any]]) -> list[str]:
        """Analyze executions and generate observations."""
        observations = []

        # Check for WATCH status increases
        watch_increases = sum(
            1
            for e in executions
            if e.get("trust_phase", {}).get("trust_status_after") == "WATCH"
        )
        if watch_increases > 0:
            observations.append(f"✓ WATCH status increased ({watch_increases} cases)")

        # Check for rollbacks
        rollbacks = sum(
            1 for e in executions if e.get("rollback_phase", {}).get("rollback_triggered")
        )
        if rollbacks > 0:
            observations.append(f"✓ Rollback occurred ({rollbacks} cases)")

        # Check for pressure acceleration
        pressures = [e["operational_metrics"]["pressure_score_after"] for e in executions]
        if len(pressures) > 2:
            recent_trend = pressures[-1] - pressures[-2]
            if recent_trend > 0.05:
                observations.append(f"⚠ Pressure acceleration detected (delta: {recent_trend:.3f})")

        # Check for recoveries
        recoveries = sum(
            1
            for e in executions
            if e.get("trust_phase", {}).get("trust_status_after") == "TRUSTED"
            and e.get("trust_phase", {}).get("trust_status_before")
            in ["WATCH", "REVIEW"]
        )
        if recoveries > 0:
            observations.append(f"✓ Recovery successful ({recoveries} cases)")

        # Check for timeout cascades
        timeouts = sum(
            1 for e in executions if e.get("operational_metrics", {}).get("timeout")
        )
        if timeouts == 0:
            observations.append("✓ No timeout cascade detected (good)")

        return observations

    def _analyze_questions(self, executions: list[Dict[str, Any]]) -> list[str]:
        """Generate questions based on execution data."""
        questions = []

        # Recovery speed question
        recovery_latencies = [
            e["operational_metrics"]["recovery_latency"]
            for e in executions
            if e["operational_metrics"]["recovery_latency"] > 0
        ]
        if recovery_latencies:
            avg_latency = sum(recovery_latencies) / len(recovery_latencies)
            questions.append(f"Is recovery speed optimal? (avg: {avg_latency:.1f}s)")

        # Oscillation question
        trust_transitions = sum(
            1
            for e in executions
            if e.get("trust_phase", {}).get("trust_status_before")
            != e.get("trust_phase", {}).get("trust_status_after")
        )
        if trust_transitions > 2:
            questions.append(
                f"Oscillation frequency baseline? ({trust_transitions} transitions)"
            )

        # Cascade question
        cascade_stages = [
            e["cascade_phase"]["cascade_stage_after"] for e in executions
        ]
        if max(cascade_stages) > 0:
            questions.append(
                f"Cascade progression? (max stage: {max(cascade_stages)})"
            )

        return questions

    def _analyze_signals(self, executions: list[Dict[str, Any]]) -> Dict[str, int]:
        """Analyze which signals are firing."""
        signals_firing = {}

        for execution in executions:
            for signal in execution.get("trust_phase", {}).get("degradation_signals", []):
                signals_firing[signal] = signals_firing.get(signal, 0) + 1

        return signals_firing

    def _analyze_weekly_observations(
        self, executions: list[Dict[str, Any]]
    ) -> list[str]:
        """Generate weekly-level observations."""
        observations = []

        if not executions:
            return observations

        # Trust distribution
        trust_dist = {}
        for e in executions:
            status = e.get("trust_phase", {}).get("trust_status_after", "UNKNOWN")
            trust_dist[status] = trust_dist.get(status, 0) + 1

        if trust_dist:
            observations.append(f"Trust distribution: {trust_dist}")

        # Recovery success rate
        recoveries = sum(
            1
            for e in executions
            if e.get("trust_phase", {}).get("trust_status_after") == "TRUSTED"
        )
        recovery_rate = (recoveries / len(executions) * 100) if executions else 0
        if recovery_rate > 70:
            observations.append(f"Recovery rate exceeds 70% (actual: {recovery_rate:.1f}%)")

        # Oscillation check
        transitions = sum(
            1
            for e in executions
            if e.get("trust_phase", {}).get("trust_status_before")
            != e.get("trust_phase", {}).get("trust_status_after")
        )
        if transitions <= len(executions) // 7:  # <= 1 per day
            observations.append("No sustained oscillation observed")

        # Cascade check
        max_cascade = max(
            (e["cascade_phase"]["cascade_stage_after"] for e in executions), default=0
        )
        if max_cascade <= 2:
            observations.append("Cascade stages remain controlled")

        return observations


# ============ Example Usage ============

if __name__ == "__main__":
    # This is a reference example. In practice, you would:
    # 1. Import your PatternRecord and execution loop
    # 2. Call harness.record_execution() after each execution
    # 3. Call harness.generate_daily_memo() at end of day
    # 4. Call harness.generate_weekly_summary() at end of week
    # 5. Update audit inventory as you learn

    print("Phase 7B Execution Harness initialized.")
    print("See PHASE7B_INTEGRATION_GUIDE.md for integration instructions.")
