# Task 2: Soft-Gate v0.1 Builder Design

**Phase:** Observation-Only to Execution-Ready Bridge  
**Date:** 2026-06-07  
**Deadline:** 2026-06-20 (implementation complete)  
**Owner:** ao495

**Version:** 0.1 (WARN-only, no auto-block)

---

## 1. Executive Summary

Task 2 designs the soft-gate builder that converts LRI-22 v0.3 **decision_output** into **execution-safe actions**.

### Core Principle

```
Input:  decision_output (GO/WATCH/HOLD + reasoning)
  ↓
Transform: Convert to soft-gate action
  ↓
Output: Warn-only mode (never blocks, only logs)
  ↓
Safety: Integration test → regression pack → 2026-06-15 decision
```

### v0.1 Constraint

**WARN-ONLY OPERATION:**
```
GO    → Allow + log "soft-gate consensus reached"
WATCH → Warn + log "soft-gate marginal, investigate"
HOLD  → Warn-high + log "soft-gate blocked due to..."
```

**NEVER:**
```
✗ Auto-block (will be v0.2+)
✗ Enforce control (will be v0.2+)
✗ Modify baseline retrieval (observation-only promise)
```

---

## 2. Design Overview

### 2.1 Component Architecture

```
┌─────────────────────────────────────────────────┐
│  LRI-22 v0.3 Decision Output                    │
│  (decision: GO/WATCH/HOLD + reasons + actions)  │
└──────────────────┬──────────────────────────────┘
                   │
                   ↓
┌─────────────────────────────────────────────────┐
│  Soft-Gate v0.1 Builder                         │
│                                                   │
│  1. Input Contract Validator                    │
│     └─ Verify decision_output schema            │
│                                                   │
│  2. Decision Transformer                        │
│     └─ GO/WATCH/HOLD → action                   │
│                                                   │
│  3. Action Executor (WARN-only)                 │
│     ├─ Allow + log (GO)                         │
│     ├─ Warn + log (WATCH)                       │
│     └─ Warn-high + log (HOLD)                   │
│                                                   │
│  4. Audit Trail                                 │
│     └─ decision_output_audit.jsonl              │
└──────────────────┬──────────────────────────────┘
                   │
                   ↓
┌─────────────────────────────────────────────────┐
│  Soft-Gate Action (WARN-only mode)              │
│                                                   │
│  ├─ decision: GO/WATCH/HOLD                     │
│  ├─ action: allow/warn/warn-high                │
│  ├─ log_level: INFO/WARNING/ERROR               │
│  ├─ audit_id: unique identifier                 │
│  └─ timestamp: ISO 8601                         │
└─────────────────────────────────────────────────┘
```

---

## 3. Input Contract

### 3.1 Decision Output Format

**Source:** `reports/lri22/decision_output_actual_*.json`

```json
{
  "decision": "GO" | "WATCH" | "HOLD",
  "timestamp": "ISO 8601",
  "active_profile": "low_pressure" | "medium_pressure" | "high_pressure",
  "gate_results": {
    "evidence_freshness": {...},
    "trust_confidence": {...},
    "pressure_profile": {...},
    "non_interference": {...}
  },
  "reasons": [{...}],  // empty for GO
  "next_actions": [{...}],  // always present
  "monitoring": {...},
  "reassessment_date": "ISO 8601 or null",
  "reassessment_criteria": [...] or null,
  "decision_rationale": "string"
}
```

### 3.2 Validation Rules

**Validator must check:**

1. ✅ All 9 required fields present
2. ✅ decision ∈ {GO, WATCH, HOLD}
3. ✅ timestamp is valid ISO 8601
4. ✅ gate_results has all 4 subkeys
5. ✅ reasons is empty for GO, non-empty for WATCH/HOLD
6. ✅ next_actions is non-empty (all decisions)
7. ✅ reassessment fields correct for decision type
8. ✅ decision_rationale is non-empty

**Failure Mode:**
```
If validation fails:
  → Raise InputContractError
  → Log decision_output to dead_letter.jsonl
  → Alert ao495
  → Do not proceed to Transform
```

---

## 4. Decision Transformer

### 4.1 Transformation Table

```yaml
Input Decision: GO
  ├─ Condition: All gates pass
  ├─ Meaning: Soft-gate consensus reached
  ├─ Action: ALLOW (with soft-gate recommendation active)
  ├─ Log Level: INFO
  └─ Output:
      {
        "decision": "GO",
        "action": "allow",
        "log_level": "INFO",
        "message": "Soft-gate consensus reached. Observation-only mode active."
      }

Input Decision: WATCH
  ├─ Condition: One or more gates marginal
  ├─ Meaning: Investigation required, cannot proceed
  ├─ Action: WARN (soft-gate not ready)
  ├─ Log Level: WARNING
  └─ Output:
      {
        "decision": "WATCH",
        "action": "warn",
        "log_level": "WARNING",
        "message": "Soft-gate marginal: {reason 1}, {reason 2}, ... Reassess {date}"
      }

Input Decision: HOLD
  ├─ Condition: Critical constraint violated
  ├─ Meaning: Blocker prevents all further action
  ├─ Action: WARN-HIGH (critical issue)
  ├─ Log Level: ERROR
  └─ Output:
      {
        "decision": "HOLD",
        "action": "warn_high",
        "log_level": "ERROR",
        "message": "Soft-gate HOLD: critical violation. {reason}. Required actions: {actions}"
      }
```

### 4.2 Transformer Implementation

```python
class DecisionTransformer:
    
    def transform(self, decision_output: dict) -> dict:
        """
        Convert decision_output to soft-gate action.
        
        Args:
            decision_output: LRI-22 v0.3 decision_output JSON
        
        Returns:
            soft_gate_action: {decision, action, log_level, message}
        
        Raises:
            InputContractError: if decision_output invalid
        """
        
        # Step 1: Validate input contract
        self._validate_input_contract(decision_output)
        
        # Step 2: Extract decision and reasoning
        decision = decision_output["decision"]
        rationale = decision_output["decision_rationale"]
        reasons = decision_output.get("reasons", [])
        next_actions = decision_output.get("next_actions", [])
        reassessment_date = decision_output.get("reassessment_date")
        
        # Step 3: Transform to action
        if decision == "GO":
            action = "allow"
            log_level = "INFO"
            message = f"Soft-gate consensus reached. {rationale}"
        
        elif decision == "WATCH":
            action = "warn"
            log_level = "WARNING"
            reason_text = ", ".join([r["interpretation"] for r in reasons])
            reassess_text = f"Reassess {reassessment_date}" if reassessment_date else "Reassess ASAP"
            message = f"Soft-gate marginal: {reason_text}. {reassess_text}."
        
        elif decision == "HOLD":
            action = "warn_high"
            log_level = "ERROR"
            reason_text = reasons[0]["interpretation"] if reasons else "Unspecified"
            action_text = ", ".join([a["description"][:50] for a in next_actions[:3]])
            message = f"Soft-gate HOLD: {reason_text}. Required: {action_text}"
        
        else:
            raise ValueError(f"Invalid decision: {decision}")
        
        # Step 4: Return transformed action
        return {
            "decision": decision,
            "action": action,
            "log_level": log_level,
            "message": message,
            "timestamp": decision_output["timestamp"],
            "audit_id": self._generate_audit_id(),
            "original_decision_output": decision_output
        }
    
    def _validate_input_contract(self, decision_output: dict) -> None:
        """Validate decision_output against v0.3 schema."""
        # Implement validation rules from validation_rules.md
        # (See section 3.2)
        pass
    
    def _generate_audit_id(self) -> str:
        """Generate unique audit ID for tracking."""
        import uuid
        return f"soft-gate-{uuid.uuid4().hex[:12]}"
```

---

## 5. Action Executor (WARN-Only)

### 5.1 Execution Modes

v0.1 supports only **WARN-only** mode. No auto-block.

```
Mode: WARN-ONLY (v0.1)
├─ GO: log INFO, soft-gate recommendation available but not enforced
├─ WATCH: log WARNING, recommend investigation
└─ HOLD: log ERROR, indicate blocker

Mode: WARN-BLOCK (v0.2, future)
├─ GO: allow (enforce soft-gate recommendation)
├─ WATCH: warn (require manual override to proceed)
└─ HOLD: block (prevent execution)
```

### 5.2 Action Executor Implementation

```python
class SoftGateActionExecutor:
    
    def __init__(self, mode: str = "warn_only"):
        """
        Initialize executor.
        
        Args:
            mode: "warn_only" (v0.1) or "warn_block" (v0.2+)
        """
        assert mode in ("warn_only", "warn_block"), f"Invalid mode: {mode}"
        self.mode = mode
        self.audit_log = []
    
    def execute(self, soft_gate_action: dict) -> dict:
        """
        Execute soft-gate action.
        
        Args:
            soft_gate_action: {decision, action, log_level, message, ...}
        
        Returns:
            execution_result: {success, log_entry, metadata}
        """
        
        # Step 1: Log the action
        log_entry = self._create_log_entry(soft_gate_action)
        self.audit_log.append(log_entry)
        
        # Step 2: Warn/block based on mode
        if self.mode == "warn_only":
            # v0.1: Only warn, never block
            self._log(soft_gate_action["log_level"], soft_gate_action["message"])
            result = self._execute_warn_only(soft_gate_action)
        
        elif self.mode == "warn_block":
            # v0.2+: Warn or block
            self._log(soft_gate_action["log_level"], soft_gate_action["message"])
            result = self._execute_warn_block(soft_gate_action)
        
        # Step 3: Return execution result
        return {
            "success": True,
            "log_entry": log_entry,
            "mode": self.mode,
            "metadata": {
                "audit_id": soft_gate_action["audit_id"],
                "decision": soft_gate_action["decision"],
                "action": soft_gate_action["action"]
            }
        }
    
    def _execute_warn_only(self, soft_gate_action: dict) -> dict:
        """
        v0.1: WARN-only mode. Never block.
        
        GO    → allow + log
        WATCH → warn + log
        HOLD  → warn_high + log
        """
        decision = soft_gate_action["decision"]
        
        if decision == "GO":
            return {
                "action_taken": "ALLOW",
                "enforcement": False,
                "reason": "Soft-gate consensus reached (WARN-only, observation-only)"
            }
        
        elif decision == "WATCH":
            return {
                "action_taken": "WARN",
                "enforcement": False,
                "reason": "Soft-gate marginal (WARN-only, no enforcement)"
            }
        
        elif decision == "HOLD":
            return {
                "action_taken": "WARN_HIGH",
                "enforcement": False,
                "reason": "Soft-gate blocker (WARN-only, no enforcement)"
            }
    
    def _execute_warn_block(self, soft_gate_action: dict) -> dict:
        """
        v0.2+: WARN-BLOCK mode. Can block.
        
        GO    → allow (enforce)
        WATCH → warn + require override
        HOLD  → block
        """
        # Not implemented in v0.1
        raise NotImplementedError("warn_block mode is v0.2+")
    
    def _create_log_entry(self, soft_gate_action: dict) -> dict:
        """Create audit log entry."""
        return {
            "timestamp": soft_gate_action["timestamp"],
            "audit_id": soft_gate_action["audit_id"],
            "decision": soft_gate_action["decision"],
            "action": soft_gate_action["action"],
            "log_level": soft_gate_action["log_level"],
            "message": soft_gate_action["message"],
            "mode": self.mode
        }
    
    def _log(self, level: str, message: str) -> None:
        """Log message to appropriate level."""
        import logging
        logger = logging.getLogger("soft-gate")
        
        if level == "INFO":
            logger.info(message)
        elif level == "WARNING":
            logger.warning(message)
        elif level == "ERROR":
            logger.error(message)
    
    def get_audit_log(self) -> list:
        """Return audit log for this session."""
        return self.audit_log
```

---

## 6. Audit Trail

### 6.1 Audit Log Format

**File:** `no_stall/soft_gate/decision_output_audit.jsonl`

```jsonl
{"timestamp": "2026-06-15T14:30:00Z", "audit_id": "soft-gate-abc123", "decision": "GO", "action": "allow", "log_level": "INFO", "message": "..."}
{"timestamp": "2026-06-15T14:31:00Z", "audit_id": "soft-gate-def456", "decision": "WATCH", "action": "warn", "log_level": "WARNING", "message": "..."}
```

### 6.2 Audit Fields

```yaml
timestamp:        ISO 8601 (when decision executed)
audit_id:         unique identifier (for tracing)
decision:         GO / WATCH / HOLD
action:           allow / warn / warn_high
log_level:        INFO / WARNING / ERROR
message:          human-readable explanation
mode:             warn_only (v0.1) / warn_block (v0.2+)
decision_source:  dry-run / 2026-06-15-official / etc.
```

---

## 7. Integration Test Design

### 7.1 Test Cases

**Use 5 critical conflict cases as regression pack:**

```
1. Case 1.1 (Component floor) → WATCH
2. Case 1.3 (Aggregate) → WATCH
3. Case 2.1 (Confidence) → WATCH
4. Case 3.2 (Multiple stale) → HOLD
5. Case 4.1 (Non-interference) → HOLD

Plus:
6. DRY-RUN (Normal system) → GO
```

### 7.2 Test Execution

```python
def test_soft_gate_builder():
    """Integration test for soft-gate v0.1 builder."""
    
    builder = SoftGateBuilder(mode="warn_only")
    
    # Test normal case (dry-run)
    result = builder.build(decision_output_dryrun)
    assert result["decision"] == "GO"
    assert result["action"] == "allow"
    assert result["log_level"] == "INFO"
    
    # Test conflict cases
    test_cases = [
        (conflict_case_1_1, "WATCH", "warn"),
        (conflict_case_1_3, "WATCH", "warn"),
        (conflict_case_2_1, "WATCH", "warn"),
        (conflict_case_3_2, "HOLD", "warn_high"),
        (conflict_case_4_1, "HOLD", "warn_high"),
    ]
    
    for decision_output, expected_decision, expected_action in test_cases:
        result = builder.build(decision_output)
        assert result["decision"] == expected_decision
        assert result["action"] == expected_action
        assert result["log_level"] in ("WARNING", "ERROR")
    
    # Verify audit log
    audit_log = builder.get_audit_log()
    assert len(audit_log) == 6  # dryrun + 5 conflict cases
    
    print("✅ All tests passed")
```

---

## 8. Implementation Timeline

### 2026-06-07 (Today)
- ✅ Design doc created
- ✅ Contract defined
- ✅ Transformer designed

### 2026-06-08 ~ 09
- [ ] Implement DecisionTransformer class
- [ ] Implement ActionExecutor (warn_only mode)
- [ ] Create unit tests

### 2026-06-10 ~ 11
- [ ] Integration test with 6 cases (dryrun + 5 conflict)
- [ ] Audit trail implementation
- [ ] End-to-end test

### 2026-06-12 ~ 13
- [ ] Code review
- [ ] Documentation
- [ ] Regression pack finalization

### 2026-06-14
- [ ] Ready for 2026-06-15 decision

---

## 9. Success Criteria

### v0.1 Acceptance Criteria

```
✅ Input Contract
   - All decision_output validation rules implemented
   - Invalid inputs rejected with clear error messages

✅ Decision Transformer
   - GO/WATCH/HOLD transformed to allow/warn/warn_high
   - Messages include decision rationale and next_actions

✅ Action Executor (WARN-only)
   - v0.1 never blocks (GO/WATCH/HOLD all log only)
   - Audit trail captures all decisions
   - Log levels correct (INFO/WARNING/ERROR)

✅ Integration Test
   - 6/6 cases (dryrun + 5 conflict) pass
   - Regression pack validated
   - Audit log has 6 entries with correct format

✅ Safety
   - No baseline modification
   - No auto-block
   - Pure observation-only mode
   - Audit trail complete
```

---

## 10. Constraints

### MUST HAVE

```
✅ WARN-only mode (no auto-block)
✅ Input contract validation (reject invalid decision_output)
✅ Audit trail (all decisions logged)
✅ 5 conflict cases + dryrun pass regression pack
✅ Documentation (this design doc)
```

### MUST NOT

```
✗ Auto-block (v0.2+)
✗ Modify baseline retrieval
✗ Enforce control flow changes
✗ Skip audit logging
✗ Ignore invalid decision_output
```

---

## 11. Rollback Plan

If integration tests fail:

```
Step 1: Identify failure case
Step 2: Review decision_output for that case
Step 3: Check if decision_output is invalid
   → If invalid: fix LRI-22 v0.3 logic
   → If valid: fix builder implementation
Step 4: Re-run regression pack
Step 5: Sign off on fix
```

---

## 12. Handoff to v0.2

After v0.1 is complete and tested, v0.2 will add:

```
v0.2 Enhancements:
  - WARN-BLOCK mode (can block on WATCH/HOLD)
  - Manual override mechanism
  - Integration with actual retrieval pipeline
  - Monitoring dashboard
  - Metrics collection (activation rate, false positives)
```

But v0.1 is **observation-only, audit-focused, safe-by-default.**

---

## 13. Next Actions

1. **Code:** Implement DecisionTransformer + ActionExecutor
2. **Test:** Run 6-case regression pack
3. **Review:** Code review + design review
4. **Document:** Finalize implementation docs
5. **Ready:** Hand off to 2026-06-15 decision execution

---

**Design Status:** ✅ READY FOR IMPLEMENTATION  
**Owner:** ao495  
**Deadline:** Implementation complete by 2026-06-14
