"""Phase 7B Telemetry Recorder: Full operational state capture per execution."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import asdict

logger = logging.getLogger(__name__)


class TelemetryRecorder:
    """Records full execution state to JSONL for Phase 7B analysis."""

    def __init__(self, log_path: str = "phase7b_execution_log.jsonl"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record_execution(
        self,
        execution_id: str,
        task_info: Dict[str, Any],
        recommendation: Dict[str, Any],
        approval: Dict[str, Any],
        execution: Dict[str, Any],
        rollback: Dict[str, Any],
        metrics: Dict[str, Any],
        trust: Dict[str, Any],
        cascade: Dict[str, Any],
        recovery: Dict[str, Any],
    ) -> None:
        """
        Record complete execution state to JSONL.

        Args:
            execution_id: Unique execution identifier (exec_20260527_001)
            task_info: Task hash, class, operation name
            recommendation: Recommendation type and confidence
            approval: Approval decision and metadata
            execution: Execution result (success, duration)
            rollback: Rollback info (triggered, reason)
            metrics: Pressure, variance, timeout, recovery latency
            trust: Trust status before/after, decay_factor, signals
            cascade: Cascade stage before/after
            recovery: Recovery state before/after
        """
        record = {
            "execution_id": execution_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "task_info": task_info,
            "recommendation_phase": recommendation,
            "approval_phase": approval,
            "execution_phase": execution,
            "rollback_phase": rollback,
            "operational_metrics": metrics,
            "trust_phase": trust,
            "cascade_phase": cascade,
            "recovery_tracking": recovery,
        }

        # Append to JSONL
        with open(self.log_path, "a") as f:
            f.write(json.dumps(record) + "\n")

        logger.info(f"Recorded execution: {execution_id}")

    def load_all_executions(self) -> list[Dict[str, Any]]:
        """Load all recorded executions from JSONL."""
        if not self.log_path.exists():
            return []

        executions = []
        with open(self.log_path, "r") as f:
            for line in f:
                if line.strip():
                    executions.append(json.loads(line))
        return executions

    def get_execution_count(self) -> int:
        """Get total number of recorded executions."""
        return len(self.load_all_executions())

    def get_date_executions(self, date_str: str) -> list[Dict[str, Any]]:
        """Get executions from a specific date (YYYY-MM-DD)."""
        executions = self.load_all_executions()
        date_prefix = date_str + "T"
        return [e for e in executions if e["timestamp"].startswith(date_prefix)]


class DailyObservationMemo:
    """Lightweight daily observation tracking for Phase 7B."""

    def __init__(self, memo_dir: str = "no_stall/phase7b/daily_memos"):
        self.memo_dir = Path(memo_dir)
        self.memo_dir.mkdir(parents=True, exist_ok=True)

    def create_memo(
        self,
        date_str: str,  # YYYY-MM-DD
        execution_count: int,
        observations: list[str],
        questions: list[str],
        signals_firing: Dict[str, int],
    ) -> Path:
        """Create daily observation memo."""
        memo = {
            "date": date_str,
            "executions": execution_count,
            "observations": observations,
            "questions": questions,
            "signals_firing": signals_firing,
        }

        memo_path = self.memo_dir / f"memo_{date_str}.json"
        with open(memo_path, "w") as f:
            json.dump(memo, f, indent=2)

        logger.info(f"Created daily memo: {memo_path}")
        return memo_path


class WeeklyOperationalSummary:
    """Aggregated weekly operational summary for Phase 7B."""

    def __init__(self, summary_dir: str = "no_stall/phase7b/weekly_summaries"):
        self.summary_dir = Path(summary_dir)
        self.summary_dir.mkdir(parents=True, exist_ok=True)

    def compute_weekly_summary(
        self,
        week_start: str,  # YYYY-MM-DD
        executions: list[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Compute aggregated metrics from week's executions.

        Categories:
        1. Implementation status
        2. Signal validation
        3. Failure patterns observed
        4. Safety boundary verification
        5. Open questions progress
        """
        if not executions:
            return {"week": week_start, "executions": 0}

        # Extract metrics
        pressures = [
            e["operational_metrics"]["pressure_score_after"]
            for e in executions
            if "operational_metrics" in e
        ]
        trust_statuses = [
            e["trust_phase"]["trust_status_after"]
            for e in executions
            if "trust_phase" in e
        ]
        rollback_count = sum(
            1 for e in executions
            if e.get("rollback_phase", {}).get("rollback_triggered", False)
        )
        timeout_count = sum(
            1 for e in executions
            if e.get("operational_metrics", {}).get("timeout", False)
        )
        recovery_attempts = sum(
            1 for e in executions
            if e.get("recovery_tracking", {}).get("in_recovery_after", False)
        )

        # Trust distribution
        trust_dist = {}
        for status in trust_statuses:
            trust_dist[status] = trust_dist.get(status, 0) + 1

        # Cascade stage tracking
        cascade_stages = {}
        for e in executions:
            stage = e.get("cascade_phase", {}).get("cascade_stage_after", 0)
            cascade_stages[f"stage_{stage}"] = cascade_stages.get(f"stage_{stage}", 0) + 1

        summary = {
            "week": week_start,
            "execution_count": len(executions),
            "metrics": {
                "avg_pressure": sum(pressures) / len(pressures) if pressures else 0,
                "max_pressure": max(pressures) if pressures else 0,
                "min_pressure": min(pressures) if pressures else 0,
                "pressure_std": self._std_dev(pressures) if len(pressures) > 1 else 0,
                "trust_distribution": trust_dist,
                "rollback_count": rollback_count,
                "timeout_count": timeout_count,
                "recovery_attempts": recovery_attempts,
                "cascade_stage_distribution": cascade_stages,
            },
            "observations": [],
        }

        return summary

    def save_summary(self, summary: Dict[str, Any], week_start: str) -> Path:
        """Save weekly summary to file."""
        summary_path = self.summary_dir / f"summary_{week_start}.json"
        with open(summary_path, "w") as f:
            json.dump(summary, f, indent=2)

        logger.info(f"Created weekly summary: {summary_path}")
        return summary_path

    @staticmethod
    def _std_dev(values: list[float]) -> float:
        """Calculate standard deviation."""
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        return variance ** 0.5


class OperationalAuditTracker:
    """5-category operational audit for Phase 7B."""

    def __init__(self, audit_dir: str = "no_stall/phase7b/audit"):
        self.audit_dir = Path(audit_dir)
        self.audit_dir.mkdir(parents=True, exist_ok=True)

    def init_audit_tables(self) -> None:
        """Initialize the 5 audit category files."""
        categories = [
            "implementation_assets.json",
            "signal_inventory.json",
            "failure_patterns.json",
            "safety_boundaries.json",
            "open_questions.json",
        ]

        for category in categories:
            path = self.audit_dir / category
            if not path.exists():
                with open(path, "w") as f:
                    json.dump({"entries": [], "last_updated": datetime.utcnow().isoformat()}, f)

    def update_signal_inventory(
        self,
        signal_name: str,
        evidence_level: str,  # Strong/Moderate/Promising/Theoretical/Weak
        notes: str,
        action: str,
    ) -> None:
        """Update signal inventory entry."""
        path = self.audit_dir / "signal_inventory.json"

        with open(path, "r") as f:
            data = json.load(f)

        # Check if signal exists
        signal = next((e for e in data["entries"] if e["signal"] == signal_name), None)
        if signal:
            signal["evidence_level"] = evidence_level
            signal["notes"] = notes
            signal["action"] = action
            signal["last_updated"] = datetime.utcnow().isoformat()
        else:
            data["entries"].append({
                "signal": signal_name,
                "evidence_level": evidence_level,
                "notes": notes,
                "action": action,
                "last_updated": datetime.utcnow().isoformat(),
            })

        data["last_updated"] = datetime.utcnow().isoformat()
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    def update_failure_pattern(
        self,
        pattern_name: str,
        observed: bool,
        phase6_data: Optional[str],
        detection_method: str,
        mitigation: str,
    ) -> None:
        """Update failure pattern inventory entry."""
        path = self.audit_dir / "failure_patterns.json"

        with open(path, "r") as f:
            data = json.load(f)

        pattern = next((e for e in data["entries"] if e["pattern"] == pattern_name), None)
        if pattern:
            pattern["observed"] = observed
            pattern["phase6_data"] = phase6_data
            pattern["detection"] = detection_method
            pattern["mitigation"] = mitigation
            pattern["last_updated"] = datetime.utcnow().isoformat()
        else:
            data["entries"].append({
                "pattern": pattern_name,
                "observed": observed,
                "phase6_data": phase6_data,
                "detection": detection_method,
                "mitigation": mitigation,
                "last_updated": datetime.utcnow().isoformat(),
            })

        data["last_updated"] = datetime.utcnow().isoformat()
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
