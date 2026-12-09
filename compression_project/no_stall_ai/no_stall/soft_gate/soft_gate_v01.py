"""
LRI-22 v0.3 Soft-Gate v0.1 Builder

Converts decision_output (GO/WATCH/HOLD) to soft-gate actions (WARN-only mode).

Core Principle:
  - Input: decision_output JSON (from LRI-22 v0.3)
  - Transform: GO/WATCH/HOLD → allow/warn/warn_high
  - Output: Audit trail (never blocks, observation-only)
  - Safety: Pure logging, no auto-block, no baseline modification

Version: 0.1 (WARN-only, v0.2+ will add WARN-BLOCK mode)
"""

import json
import logging
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


# ============================================================================
# 1. LOGGER SETUP
# ============================================================================

logger = logging.getLogger("soft-gate")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] soft-gate: %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


# ============================================================================
# 2. INPUT VALIDATOR
# ============================================================================

class InputContractError(Exception):
    """Raised when decision_output violates input contract."""
    pass


class InputValidator:
    """
    Validates decision_output against LRI-22 v0.3 schema.

    Rules:
      1. All 9 required fields present
      2. decision ∈ {GO, WATCH, HOLD}
      3. timestamp is valid ISO 8601
      4. gate_results has all 4 subkeys
      5. reasons is empty for GO, non-empty for WATCH/HOLD
      6. next_actions is non-empty (all decisions)
      7. reassessment fields correct for decision type
      8. decision_rationale is non-empty
    """

    REQUIRED_FIELDS = [
        "decision",
        "timestamp",
        "active_profile",
        "gate_results",
        "reasons",
        "next_actions",
        "monitoring",
        "reassessment_date",
        "reassessment_criteria",
        "decision_rationale",
    ]

    REQUIRED_GATE_SUBKEYS = [
        "evidence_freshness",
        "trust_confidence",
        "pressure_profile",
        "non_interference",
    ]

    VALID_DECISIONS = {"GO", "WATCH", "HOLD"}

    @classmethod
    def validate(cls, decision_output: Dict[str, Any]) -> None:
        """
        Validate decision_output.

        Args:
            decision_output: LRI-22 v0.3 decision_output JSON

        Raises:
            InputContractError: if validation fails
        """

        # Rule 1: All required fields present
        for field in cls.REQUIRED_FIELDS:
            if field not in decision_output:
                raise InputContractError(f"Missing required field: {field}")

        # Rule 2: decision is valid
        decision = decision_output.get("decision")
        if decision not in cls.VALID_DECISIONS:
            raise InputContractError(
                f"Invalid decision: {decision} not in {cls.VALID_DECISIONS}"
            )

        # Rule 3: timestamp is valid ISO 8601
        timestamp = decision_output.get("timestamp")
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except (ValueError, AttributeError, TypeError):
            raise InputContractError(f"Invalid timestamp: {timestamp}")

        # Rule 4: gate_results has all subkeys
        gate_results = decision_output.get("gate_results", {})
        for subkey in cls.REQUIRED_GATE_SUBKEYS:
            if subkey not in gate_results:
                raise InputContractError(
                    f"Missing gate_results subkey: {subkey}"
                )

        # Rule 5: reasons field correct for decision type
        reasons = decision_output.get("reasons", [])
        if decision == "GO" and len(reasons) > 0:
            raise InputContractError(
                "GO decision should have empty reasons"
            )
        if decision in ("WATCH", "HOLD") and len(reasons) == 0:
            raise InputContractError(
                f"{decision} decision must have non-empty reasons"
            )

        # Rule 6: next_actions is non-empty
        next_actions = decision_output.get("next_actions", [])
        if len(next_actions) == 0:
            raise InputContractError("next_actions cannot be empty")

        # Rule 7: reassessment fields correct for decision type
        reassessment_date = decision_output.get("reassessment_date")
        reassessment_criteria = decision_output.get("reassessment_criteria")

        if decision == "GO":
            if reassessment_date is not None or reassessment_criteria is not None:
                raise InputContractError(
                    "GO decision should have null reassessment fields"
                )
        else:  # WATCH or HOLD
            if reassessment_date is None or reassessment_criteria is None:
                raise InputContractError(
                    f"{decision} decision requires non-null reassessment fields"
                )

        # Rule 8: decision_rationale is non-empty
        rationale = decision_output.get("decision_rationale", "")
        if not rationale or len(rationale.strip()) == 0:
            raise InputContractError("decision_rationale cannot be empty")


# ============================================================================
# 3. DECISION TRANSFORMER
# ============================================================================

class DecisionTransformer:
    """
    Transforms decision_output to soft-gate action.

    Transformation Table:
      GO    → action: "allow",     log_level: "INFO"
      WATCH → action: "warn",      log_level: "WARNING"
      HOLD  → action: "warn_high", log_level: "ERROR"
    """

    @classmethod
    def transform(cls, decision_output: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform decision_output to soft-gate action.

        Args:
            decision_output: Validated LRI-22 v0.3 decision_output

        Returns:
            soft_gate_action: {decision, action, log_level, message, ...}
        """

        decision = decision_output["decision"]
        rationale = decision_output["decision_rationale"]
        reasons = decision_output.get("reasons", [])
        next_actions = decision_output.get("next_actions", [])
        reassessment_date = decision_output.get("reassessment_date")
        timestamp = decision_output["timestamp"]
        audit_id = cls._generate_audit_id()

        if decision == "GO":
            action = "allow"
            log_level = "INFO"
            message = f"Soft-gate consensus reached. {rationale}"

        elif decision == "WATCH":
            action = "warn"
            log_level = "WARNING"
            reason_strs = [r.get("interpretation", r.get("metric", "unknown"))
                          for r in reasons]
            reason_text = "; ".join(reason_strs[:2])  # First 2 reasons
            reassess_text = f"Reassess {reassessment_date}" if reassessment_date else "Reassess ASAP"
            message = f"Soft-gate marginal: {reason_text}. {reassess_text}."

        elif decision == "HOLD":
            action = "warn_high"
            log_level = "ERROR"
            primary_reason = (reasons[0].get("interpretation")
                            if reasons else "Unspecified")
            action_strs = [a.get("description", "action")[:40]
                          for a in next_actions[:2]]
            action_text = ", ".join(action_strs)
            message = f"Soft-gate HOLD: {primary_reason}. Required: {action_text}"

        else:
            raise ValueError(f"Invalid decision: {decision}")

        return {
            "decision": decision,
            "action": action,
            "log_level": log_level,
            "message": message,
            "timestamp": timestamp,
            "audit_id": audit_id,
            "original_decision_output": decision_output,
        }

    @staticmethod
    def _generate_audit_id() -> str:
        """Generate unique audit ID."""
        return f"soft-gate-{uuid.uuid4().hex[:12]}"


# ============================================================================
# 4. ACTION EXECUTOR (WARN-ONLY)
# ============================================================================

class ActionExecutor:
    """
    Executes soft-gate action in WARN-only mode.

    v0.1 CONSTRAINT: Never blocks
      GO    → allow (observation-only, no enforcement)
      WATCH → warn  (observation-only, no enforcement)
      HOLD  → warn_high (observation-only, no enforcement)
    """

    def __init__(self, mode: str = "warn_only"):
        """
        Initialize executor.

        Args:
            mode: "warn_only" (v0.1) - only supported mode
        """
        if mode != "warn_only":
            raise ValueError(f"v0.1 only supports warn_only mode, got {mode}")
        self.mode = mode
        self.execution_log = []

    def execute(
        self,
        soft_gate_action: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute soft-gate action (WARN-only).

        Args:
            soft_gate_action: Transformed action from DecisionTransformer

        Returns:
            execution_result: {success, log_entry, metadata}
        """

        decision = soft_gate_action["decision"]
        action = soft_gate_action["action"]
        log_level = soft_gate_action["log_level"]
        message = soft_gate_action["message"]
        audit_id = soft_gate_action["audit_id"]
        timestamp = soft_gate_action["timestamp"]

        # v0.1: WARN-only (never blocks)
        self._log(log_level, message)

        log_entry = {
            "timestamp": timestamp,
            "audit_id": audit_id,
            "decision": decision,
            "action": action,
            "log_level": log_level,
            "message": message,
            "mode": self.mode,
        }

        self.execution_log.append(log_entry)

        return {
            "success": True,
            "action_taken": action,
            "log_entry": log_entry,
            "mode": self.mode,
            "enforcement": False,  # v0.1: never enforced
            "reason": "WARN-only mode (v0.1)",
        }

    @staticmethod
    def _log(level: str, message: str) -> None:
        """Log to appropriate level."""
        if level == "INFO":
            logger.info(message)
        elif level == "WARNING":
            logger.warning(message)
        elif level == "ERROR":
            logger.error(message)

    def get_execution_log(self) -> List[Dict[str, Any]]:
        """Return execution log."""
        return self.execution_log


# ============================================================================
# 5. AUDIT LOGGER
# ============================================================================

def _monitoring_of(decision_output: Dict[str, Any]) -> Dict[str, Any]:
    mon = decision_output.get("monitoring")
    return mon if isinstance(mon, dict) else {}


def _source_cluster_id(decision_output: Dict[str, Any]) -> Optional[str]:
    """昇格元クラスタID（明示の cluster_id → monitoring.source_cluster の順）。"""
    return (
        decision_output.get("cluster_id")
        or _monitoring_of(decision_output).get("source_cluster")
        or None
    )


def _source_decision_id(decision_output: Dict[str, Any]) -> Optional[str]:
    """昇格元の決定ID（明示の decision_id → monitoring.decision_id の順）。"""
    return (
        decision_output.get("decision_id")
        or _monitoring_of(decision_output).get("decision_id")
        or None
    )


class AuditLogger:
    """
    Logs decision_output and execution to JSONL files.

    Files:
      - decision_output_audit.jsonl: successful decisions
      - decision_output_dead_letter.jsonl: rejected (invalid) inputs
    """

    def __init__(self, audit_dir: Path):
        """
        Initialize audit logger.

        Args:
            audit_dir: Directory for audit files
        """
        self.audit_dir = Path(audit_dir)
        self.audit_dir.mkdir(parents=True, exist_ok=True)

        self.audit_file = self.audit_dir / "decision_output_audit.jsonl"
        self.dead_letter_file = self.audit_dir / "decision_output_dead_letter.jsonl"

    def log_success(
        self,
        decision_output: Dict[str, Any],
        execution_result: Dict[str, Any]
    ) -> None:
        """
        Log successful decision execution.

        Args:
            decision_output: Original decision_output
            execution_result: Result from ActionExecutor
        """

        entry = {
            "timestamp": decision_output.get("timestamp"),
            "audit_id": execution_result["log_entry"]["audit_id"],
            "decision": decision_output["decision"],
            "action": execution_result["action_taken"],
            "log_level": execution_result["log_entry"]["log_level"],
            "message": execution_result["log_entry"]["message"],
            "mode": execution_result["mode"],
            "decision_rationale": decision_output.get("decision_rationale"),
            # 昇格元の識別情報。落とすと後段（Stage 7 集計）が呼び出し側の
            # 対象IDで補完し、別クラスタの結果が混ざる（PR #4 Codex レビュー指摘）。
            "cluster_id": _source_cluster_id(decision_output),
            "decision_id": _source_decision_id(decision_output),
        }

        with open(self.audit_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def log_rejection(
        self,
        decision_output: Optional[Dict[str, Any]],
        error: InputContractError
    ) -> None:
        """
        Log rejected (invalid) decision_output.

        Args:
            decision_output: Invalid decision_output (may be partial)
            error: InputContractError describing rejection reason
        """

        entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "audit_id": f"dead-letter-{uuid.uuid4().hex[:12]}",
            "error": str(error),
            "decision_output": decision_output,
            "status": "REJECTED",
        }

        with open(self.dead_letter_file, "a") as f:
            f.write(json.dumps(entry) + "\n")


# ============================================================================
# 6. SOFT-GATE V0.1 BUILDER (MAIN CLASS)
# ============================================================================

class SoftGateV01Builder:
    """
    Main builder class: decision_output → soft-gate action.

    Pipeline:
      1. Validate input contract (InputValidator)
      2. Transform to action (DecisionTransformer)
      3. Execute (WARN-only, ActionExecutor)
      4. Audit log (AuditLogger)
    """

    def __init__(self, audit_dir: Path = None):
        """
        Initialize builder.

        Args:
            audit_dir: Directory for audit files (default: ./no_stall/soft_gate/audit)
        """
        if audit_dir is None:
            audit_dir = Path(__file__).parent / "audit"

        self.audit_logger = AuditLogger(audit_dir)
        self.executor = ActionExecutor(mode="warn_only")

    def build(
        self,
        decision_output: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Build soft-gate action from decision_output.

        Args:
            decision_output: LRI-22 v0.3 decision_output JSON

        Returns:
            result: {success, decision, action, audit_id, ...}

        Note: Returns failure result (success=False) instead of raising
              so caller can handle gracefully.
        """

        try:
            # Step 1: Validate input contract
            InputValidator.validate(decision_output)

            # Step 2: Transform to action
            soft_gate_action = DecisionTransformer.transform(decision_output)

            # Step 3: Execute (WARN-only)
            execution_result = self.executor.execute(soft_gate_action)

            # Step 4: Audit log success
            self.audit_logger.log_success(decision_output, execution_result)

            # Step 5: Return result
            return {
                "success": True,
                "decision": decision_output["decision"],
                "action": execution_result["action_taken"],
                "audit_id": execution_result["log_entry"]["audit_id"],
                "mode": self.executor.mode,
                "enforcement": False,  # v0.1 always false
            }

        except InputContractError as e:
            # Log rejection to dead_letter
            self.audit_logger.log_rejection(decision_output, e)

            logger.error(f"Input contract violation: {e}")

            return {
                "success": False,
                "error": str(e),
                "audit_id": f"dead-letter-{uuid.uuid4().hex[:12]}",
                "decision_output": decision_output,
            }

        except Exception as e:
            # Unexpected error
            logger.error(f"Unexpected error in soft-gate builder: {e}", exc_info=True)

            self.audit_logger.log_rejection(decision_output, InputContractError(str(e)))

            return {
                "success": False,
                "error": f"Unexpected error: {e}",
                "audit_id": f"dead-letter-{uuid.uuid4().hex[:12]}",
            }

    def get_execution_log(self) -> List[Dict[str, Any]]:
        """Return all executed actions (successful only)."""
        return self.executor.get_execution_log()
