#!/usr/bin/env python
"""
Official LRI-22 Decision Execution Script

Purpose:
  Execute the 2026-06-15 LRI-22 decision with full audit trail.

Usage:
  python run_official_decision.py --dry-run   # Smoke test (no-op)
  python run_official_decision.py --live       # Actual execution (2026-06-15)

Smoke Test Mode (--dry-run):
  - Load decision_output from dry-run file
  - Execute through soft-gate builder
  - Verify audit trail
  - Check output format
  - No actual enforcement (observation-only)

Live Mode (--live):
  - Generate fresh decision_output from current system
  - Execute through soft-gate builder
  - Record audit trail
  - Trigger next phase actions (if GO)
"""

import sys
import json
import argparse
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from no_stall.soft_gate.soft_gate_v01 import (
    SoftGateV01Builder,
    InputContractError,
)


# ============================================================================
# LOGGER SETUP
# ============================================================================

logger = logging.getLogger("lri22-decision")
logger.setLevel(logging.INFO)

handler = logging.StreamHandler()
formatter = logging.Formatter(
    "%(asctime)s [%(levelname)s] lri22: %(message)s"
)
handler.setFormatter(formatter)
logger.addHandler(handler)


# ============================================================================
# CONFIGURATION
# ============================================================================

class Config:
    """Configuration for LRI-22 decision execution."""

    def __init__(self, project_root: Path):
        """Initialize configuration."""
        self.project_root = project_root
        self.reports_dir = project_root / "reports" / "lri22"
        self.audit_dir = project_root / "no_stall" / "soft_gate" / "audit"
        self.scripts_dir = project_root / "no_stall" / "scripts"

        # Decision output files
        self.dryrun_file = self.reports_dir / "decision_output_actual_dryrun_2026-06-07.json"
        self.official_file = self.reports_dir / "decision_output_official_2026-06-15.json"

        # Ensure directories exist
        self.audit_dir.mkdir(parents=True, exist_ok=True)

    def validate(self) -> None:
        """Validate configuration paths exist."""
        if not self.project_root.exists():
            raise FileNotFoundError(f"Project root not found: {self.project_root}")
        if not self.reports_dir.exists():
            raise FileNotFoundError(f"Reports dir not found: {self.reports_dir}")

        logger.info(f"Config validated: {self.project_root}")


# ============================================================================
# DECISION LOADER
# ============================================================================

class DecisionLoader:
    """Load decision_output from file."""

    @staticmethod
    def load_dryrun(dryrun_file: Path) -> Dict[str, Any]:
        """Load dry-run decision output."""
        if not dryrun_file.exists():
            raise FileNotFoundError(f"Dry-run file not found: {dryrun_file}")

        with open(dryrun_file, encoding="utf-8") as f:
            decision = json.load(f)

        logger.info(f"Loaded dry-run decision: {decision.get('decision')}")
        return decision

    @staticmethod
    def load_official(official_file: Path) -> Dict[str, Any]:
        """Load official decision output (2026-06-15)."""
        if not official_file.exists():
            raise FileNotFoundError(f"Official file not found: {official_file}")

        with open(official_file, encoding="utf-8") as f:
            decision = json.load(f)

        logger.info(f"Loaded official decision: {decision.get('decision')}")
        return decision


# ============================================================================
# EXECUTION ENGINE
# ============================================================================

class DecisionExecutionEngine:
    """Execute LRI-22 decision with audit trail."""

    def __init__(self, config: Config, mode: str):
        """
        Initialize execution engine.

        Args:
            config: Configuration
            mode: "dry_run" or "live"
        """
        self.config = config
        self.mode = mode
        self.builder = SoftGateV01Builder(audit_dir=config.audit_dir)
        self.start_time = datetime.utcnow().isoformat() + "Z"

    def execute(self, decision_output: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute decision with full audit trail.

        Args:
            decision_output: LRI-22 v0.3 decision_output JSON

        Returns:
            execution_report: Summary of execution
        """

        logger.info(f"Executing LRI-22 decision (mode: {self.mode})")
        logger.info(f"Decision: {decision_output.get('decision')}")
        logger.info(f"Profile: {decision_output.get('active_profile')}")

        # Execute through soft-gate builder
        result = self.builder.build(decision_output)

        # Build execution report
        report = self._build_report(decision_output, result)

        return report

    def _build_report(
        self,
        decision_output: Dict[str, Any],
        builder_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build execution report."""

        decision = decision_output.get("decision")
        action = builder_result.get("action")
        success = builder_result.get("success")

        if decision == "GO":
            status = "READY_FOR_SOFT_GATE_PROMOTION"
            next_step = "Deploy soft-gate v0.1 in WARN-only mode"
        elif decision == "WATCH":
            status = "REQUIRES_INVESTIGATION"
            next_step = "Execute recommended actions, reassess on date"
        elif decision == "HOLD":
            status = "BLOCKED"
            next_step = "Resolve critical blocker, re-evaluate"
        else:
            status = "ERROR"
            next_step = "Check error logs"

        return {
            "execution_report": {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "mode": self.mode,
                "start_time": self.start_time,
                "decision": decision,
                "action": action,
                "status": status,
                "success": success,
                "error": builder_result.get("error") if not success else None,
                "next_step": next_step,
                "audit_id": builder_result.get("audit_id"),
                "audit_dir": str(self.config.audit_dir),
            }
        }


# ============================================================================
# AUDIT VERIFICATION
# ============================================================================

class AuditVerifier:
    """Verify audit trail was recorded correctly."""

    @staticmethod
    def verify_audit_trail(
        audit_dir: Path,
        expected_decision: str
    ) -> Dict[str, Any]:
        """
        Verify audit trail.

        Args:
            audit_dir: Audit directory
            expected_decision: Expected decision value

        Returns:
            verification_report
        """

        audit_file = audit_dir / "decision_output_audit.jsonl"
        dead_letter_file = audit_dir / "decision_output_dead_letter.jsonl"

        verification = {
            "audit_file_exists": audit_file.exists(),
            "dead_letter_file_exists": dead_letter_file.exists(),
            "audit_entries": 0,
            "dead_letter_entries": 0,
            "latest_decision": None,
            "status": "PASS",
        }

        # Count audit entries
        if audit_file.exists():
            with open(audit_file) as f:
                lines = f.readlines()
                verification["audit_entries"] = len(lines)

                if lines:
                    latest = json.loads(lines[-1])
                    verification["latest_decision"] = latest.get("decision")

        # Count dead letter entries
        if dead_letter_file.exists():
            with open(dead_letter_file) as f:
                lines = f.readlines()
                verification["dead_letter_entries"] = len(lines)

        # Verify latest decision matches expected
        if verification["latest_decision"] != expected_decision:
            verification["status"] = "FAIL"
            verification["error"] = (
                f"Latest decision {verification['latest_decision']} "
                f"!= expected {expected_decision}"
            )

        return verification


# ============================================================================
# REPORT GENERATOR
# ============================================================================

class ReportGenerator:
    """Generate execution report."""

    @staticmethod
    def generate_report(
        execution_report: Dict[str, Any],
        audit_verification: Dict[str, Any]
    ) -> None:
        """Print formatted report."""

        report = execution_report["execution_report"]
        decision = report["decision"]
        status = report["status"]
        success = report["success"]

        print("\n" + "=" * 80)
        print("LRI-22 OFFICIAL DECISION EXECUTION REPORT")
        print("=" * 80)

        print(f"\nTimestamp: {report['timestamp']}")
        print(f"Mode:      {report['mode']}")
        print(f"Decision:  {decision}")
        print(f"Action:    {report['action']}")
        print(f"Status:    {status}")
        print(f"Success:   {success}")

        if not success:
            print(f"Error:     {report['error']}")

        print(f"\nNext Step: {report['next_step']}")
        print(f"Audit ID:  {report['audit_id']}")
        print(f"Audit Dir: {report['audit_dir']}")

        print("\n" + "-" * 80)
        print("AUDIT TRAIL VERIFICATION")
        print("-" * 80)

        print(f"Audit file exists:      {audit_verification['audit_file_exists']}")
        print(f"Dead letter file exists: {audit_verification['dead_letter_file_exists']}")
        print(f"Audit entries:          {audit_verification['audit_entries']}")
        print(f"Dead letter entries:    {audit_verification['dead_letter_entries']}")
        print(f"Latest decision:        {audit_verification['latest_decision']}")
        print(f"Verification status:    {audit_verification['status']}")

        if audit_verification["status"] != "PASS":
            print(f"Error: {audit_verification.get('error')}")

        print("\n" + "=" * 80)

        # Overall result
        if success and audit_verification["status"] == "PASS":
            print("[PASS] EXECUTION SUCCESSFUL - AUDIT VERIFIED")
        else:
            print("[FAIL] EXECUTION FAILED - CHECK LOGS")

        print("=" * 80 + "\n")


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Main entry point."""

    parser = argparse.ArgumentParser(
        description="LRI-22 Official Decision Execution"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run smoke test with dry-run decision_output"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run with live decision_output (2026-06-15)"
    )
    parser.add_argument(
        "--project-root",
        default=None,
        help="Project root directory"
    )

    args = parser.parse_args()

    # Determine mode
    if args.dry_run:
        mode = "dry_run"
    elif args.live:
        mode = "live"
    else:
        print("Must specify --dry-run or --live")
        return 1

    # Setup configuration
    if args.project_root:
        project_root = Path(args.project_root)
    else:
        # Infer from script location
        project_root = Path(__file__).parent.parent.parent

    config = Config(project_root)

    try:
        config.validate()
    except FileNotFoundError as e:
        logger.error(f"Configuration error: {e}")
        return 1

    # Load decision output
    loader = DecisionLoader()

    try:
        if mode == "dry_run":
            decision_output = loader.load_dryrun(config.dryrun_file)
        else:  # live
            decision_output = loader.load_official(config.official_file)
    except FileNotFoundError as e:
        logger.error(f"Failed to load decision: {e}")
        return 1

    # Execute decision
    engine = DecisionExecutionEngine(config, mode)

    try:
        execution_report = engine.execute(decision_output)
    except InputContractError as e:
        logger.error(f"Input contract violation: {e}")
        return 1
    except Exception as e:
        logger.error(f"Execution error: {e}", exc_info=True)
        return 1

    # Verify audit trail
    verifier = AuditVerifier()
    audit_verification = verifier.verify_audit_trail(
        config.audit_dir,
        decision_output.get("decision")
    )

    # Generate report
    ReportGenerator.generate_report(execution_report, audit_verification)

    # Return exit code based on success
    if execution_report["execution_report"]["success"] and audit_verification["status"] == "PASS":
        return 0
    else:
        return 1


if __name__ == "__main__":
    sys.exit(main())
