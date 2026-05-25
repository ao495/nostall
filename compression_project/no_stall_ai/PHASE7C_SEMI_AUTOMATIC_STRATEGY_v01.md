# Phase 7C: Semi-Automatic Control Strategy v01

**Status:** STRATEGIC PLANNING (Ready for Phase 7B completion)  
**Previous Phases:** Phase 7A (recommendations) → Phase 7B (approved execution)  
**Target:** Limited semi-automatic control with explicit constraints  
**Date:** 2026-05-25

---

## Phase Progression Overview

```
Phase 7A: OBSERVATION-ONLY
  ├─ Generate recommendations
  ├─ Never execute
  ├─ Maintain audit trail
  └─ Status: COMPLETE & VALIDATED

Phase 7B: HUMAN-APPROVED EXECUTION
  ├─ Accept recommendations
  ├─ Route to human approval
  ├─ Record executions
  ├─ Maintain rollback capability
  └─ Status: COMPLETE & VALIDATED

Phase 7C: SEMI-AUTOMATIC CONTROL (PROPOSED)
  ├─ Auto-execute for known-safe patterns
  ├─ Require approval for novel cases
  ├─ Maintain all audit/rollback
  ├─ Limited scope (safe region only)
  └─ Status: STRATEGY OUTLINED
```

---

## Core Principle

**Semi-automatic ≠ Full automatic**

```
Definition:
  Semi-automatic control = Automatic execution for KNOWN-SAFE patterns
                         + Human approval for NOVEL patterns
                         + Explicit constraints on all operations
                         + Complete audit trail maintained

Not:
  ✗ Automatic execution without constraints
  ✗ Approval waiver for repeated patterns
  ✗ Reduced audit trail
  ✗ Limited rollback capability
```

---

## Architecture: Three Execution Paths

### Path 1: Trusted Pattern (Auto-Execute)

```
Phase 7A generates recommendation
  ↓
Is this a KNOWN-SAFE pattern?
  ├─ YES → Trusted Pattern Path
  │   ├─ Auto-execute without approval
  │   ├─ Log execution immediately
  │   ├─ Monitor for anomalies
  │   ├─ Rollback available
  │   └─ Continue
  │
  └─ NO  → Novel Pattern Path (see below)
```

**Trusted Patterns = Patterns with validated history**

```
Definition:
  A pattern is trusted if:
    1. Executed >5 times previously
    2. Success rate >95% (>4.75/5)
    3. No rollbacks required
    4. No adverse effects observed
    5. Confidence score >0.90

Examples of Trusted Patterns:
  - Safe region (A-C) control changes when P < 0.25
  - Safe region recovery when variance spike detected
  - Low-complexity task decomposition (Class A-B)
```

### Path 2: Novel Pattern (Requires Approval)

```
Phase 7A generates recommendation
  ↓
Is this a KNOWN-SAFE pattern?
  └─ NO → Novel Pattern Path
      ├─ Create approval request
      ├─ Route to human
      ├─ Human reviews (with AI summary)
      ├─ Human approves/rejects
      ├─ Log decision
      └─ Execute if approved
```

**Novel Patterns = Untested or low-confidence patterns**

```
Definition:
  A pattern is novel if:
    - Execution count <5, OR
    - Success rate <95%, OR
    - Rollback previously required, OR
    - Confidence score <0.90

Action:
  Always require explicit approval before execution
```

### Path 3: Critical or Risky (Escalate)

```
Phase 7A generates recommendation
  ↓
Is this SAFE and appropriate?
  ├─ YES → Execute (via Path 1 or 2)
  │
  └─ NO → Escalation Path
      ├─ Flag for immediate review
      ├─ Do NOT execute
      ├─ Create escalation record
      ├─ Notify human with context
      └─ Await explicit decision
```

**Escalation Cases**

```
Auto-escalate if:
  - Critical region task (Class D-E) AND decomposition not possible
  - Control recommendation suggests untested control level
  - Confidence score <0.70
  - Contradictory signals detected
  - Recovery-related recommendation (≠ preventive control)
```

---

## Pattern Tracking System

### Pattern Registry (JSON)

```json
{
  "known_patterns": [
    {
      "pattern_id": "safe_region_control_level_1",
      "description": "Apply control level 1 to safe region task",
      "trigger_condition": {
        "region": "A-C",
        "pressure": {"min": 0.0, "max": 0.25},
        "task_class": ["A", "B"]
      },
      "action": {
        "type": "control_change",
        "control_level": 1
      },
      "execution_count": 12,
      "success_count": 12,
      "success_rate": 1.0,
      "rollback_count": 0,
      "confidence_score": 0.98,
      "trusted": true,
      "last_execution": "2026-05-25T05:49:00Z",
      "first_execution": "2026-05-24T12:00:00Z",
      "adverse_effects": []
    },
    {
      "pattern_id": "safe_region_control_level_2",
      "description": "Apply control level 2 to safe region task",
      "trigger_condition": {
        "region": "A-C",
        "pressure": {"min": 0.25, "max": 0.50},
        "task_class": ["B", "C"]
      },
      "action": {
        "type": "control_change",
        "control_level": 2
      },
      "execution_count": 8,
      "success_count": 8,
      "success_rate": 1.0,
      "rollback_count": 0,
      "confidence_score": 0.95,
      "trusted": true,
      "last_execution": "2026-05-25T04:30:00Z",
      "first_execution": "2026-05-23T18:00:00Z",
      "adverse_effects": []
    },
    {
      "pattern_id": "safe_region_control_level_3",
      "description": "Apply control level 3 to safe region task",
      "trigger_condition": {
        "region": "A-C",
        "pressure": {"min": 0.50, "max": 0.75},
        "task_class": ["C"]
      },
      "action": {
        "type": "control_change",
        "control_level": 3
      },
      "execution_count": 3,
      "success_count": 2,
      "success_rate": 0.67,
      "rollback_count": 1,
      "confidence_score": 0.65,
      "trusted": false,
      "last_execution": "2026-05-25T03:15:00Z",
      "first_execution": "2026-05-23T14:00:00Z",
      "adverse_effects": ["Slight latency increase on one execution"]
    }
  ]
}
```

### Trusting Process

```
When to upgrade a pattern to TRUSTED:
  Condition: success_count >= 5 AND success_rate >= 0.95
  Action:
    1. Update trusted flag to true
    2. Set auto_execute = true
    3. Log upgrade decision
    4. Monitor for first 10 auto-executions

When to downgrade a pattern:
  Condition: success_rate < 0.90 OR rollback_required
  Action:
    1. Update trusted flag to false
    2. Set auto_execute = false
    3. Require approval again
    4. Investigate root cause
```

---

## Execution Decision Logic

### Decision Tree

```
[Phase 7A Recommendation Generated]
  ↓
[1. Check Confidence]
  - confidence_score >= 0.70? 
    ├─ YES → Continue to [2]
    └─ NO  → ESCALATE (human review)

[2. Check Pattern Registry]
  - Is this a known pattern?
    ├─ YES → Check if trusted
    │   ├─ YES → Continue to [3]
    │   └─ NO  → Continue to [4]
    └─ NO  → Continue to [4]

[3. Trusted Pattern Path]
  - Auto-execute
  - Log immediately
  - Monitor for anomalies
  - Rollback available

[4. Novel Pattern Path]
  - Create approval request
  - Route to human
  - Await approval
  - Execute if approved

[5. Post-Execution]
  - Update pattern statistics
  - Check for adverse effects
  - Update trust score
  - Monitor rollback availability
```

### Pseudocode Implementation

```python
def decide_execution_path(recommendation):
    """Determine if auto-execute or require approval"""
    
    # Step 1: Check confidence threshold
    if recommendation.confidence < 0.70:
        return ESCALATE_FOR_REVIEW
    
    # Step 2: Check pattern registry
    pattern = pattern_registry.find_matching_pattern(
        recommendation.region,
        recommendation.pressure,
        recommendation.task_class,
        recommendation.action_type
    )
    
    if pattern is None:
        # Novel pattern
        return REQUIRE_HUMAN_APPROVAL
    
    if pattern.trusted and pattern.success_rate >= 0.95:
        # Trusted pattern
        return AUTO_EXECUTE
    else:
        # Known but not yet trusted
        return REQUIRE_HUMAN_APPROVAL
```

---

## Safety Constraints (Immutable)

### Hard Limits

```
✓ SAFE REGION ONLY FOR AUTO-EXECUTE
  - Auto-execute only in A-C region
  - Critical region (D-E) ALWAYS requires approval
  - Boundary region (C-D) requires approval

✓ LIMITED SCOPE
  - Single task only (no batch operations)
  - No cascade effects
  - No cross-task dependencies

✓ CONTROL CHANGES ONLY
  - Auto-execute for control level changes (safe region)
  - Decomposition ALWAYS requires approval
  - Novel control patterns require approval

✓ CONFIDENCE THRESHOLD
  - Minimum 0.70 for any action
  - Minimum 0.90 for trusted pattern
  - Minimum 0.95 success rate to remain trusted

✓ AUDIT AND ROLLBACK
  - Every execution logged
  - Every auto-execution monitored
  - Rollback always available
  - No irreversible operations
```

### Constraints Code

```python
class Phase7CConstraints:
    """Immutable safety constraints for Phase 7C"""
    
    # Region constraints
    AUTO_EXECUTE_ALLOWED_REGIONS = ["A-C"]  # Safe region only
    ALWAYS_APPROVE_REGIONS = ["D-E"]        # Critical region
    
    # Execution constraints
    MAX_SCOPE = "single_task_only"
    NO_CASCADE = True
    NO_BATCH_OPERATIONS = True
    
    # Confidence constraints
    MIN_CONFIDENCE_ANY_ACTION = 0.70
    MIN_CONFIDENCE_TRUSTED = 0.90
    MIN_SUCCESS_RATE_TRUSTED = 0.95
    
    # Action constraints
    AUTO_EXECUTE_ACTIONS = ["control_change"]
    ALWAYS_APPROVE_ACTIONS = ["decomposition", "recovery"]
    
    # Audit constraints
    AUDIT_REQUIRED = True
    ROLLBACK_REQUIRED = True
    NO_IRREVERSIBLE_OPS = True
    
    @staticmethod
    def validate_execution_plan(plan):
        """Validate plan against constraints"""
        violations = []
        
        if plan.region not in Phase7CConstraints.AUTO_EXECUTE_ALLOWED_REGIONS:
            violations.append(f"Region {plan.region} not in auto-execute list")
        
        if plan.scope != Phase7CConstraints.MAX_SCOPE:
            violations.append(f"Scope {plan.scope} exceeds maximum")
        
        if plan.confidence < Phase7CConstraints.MIN_CONFIDENCE_ANY_ACTION:
            violations.append(f"Confidence {plan.confidence} below minimum")
        
        if plan.action_type not in Phase7CConstraints.AUTO_EXECUTE_ACTIONS:
            violations.append(f"Action {plan.action_type} not in auto-execute list")
        
        return len(violations) == 0, violations
```

---

## Monitoring and Adaptation

### Real-Time Monitoring

```
During Auto-Execution:
  [Monitor these signals]
  1. Execution time (should not exceed baseline +20%)
  2. Output quality (should not drop >5%)
  3. Side effects (should be zero)
  4. Rollback requests (should be zero)
  5. Confidence score stability (should not swing >0.10)

After Auto-Execution:
  [Evaluate]
  1. Did execution succeed?
  2. Were metrics affected?
  3. Was output quality maintained?
  4. Were any adverse effects observed?
  5. Should pattern trust score change?

If anomalies detected:
  [Action]
  1. Immediate rollback available
  2. Pattern marked for review
  3. Admin notified
  4. Return to human-approval-required for this pattern
```

### Feedback Loop

```
Phase 7B: Approved & Executed
  ↓
[Success/Failure feedback]
  ├─ Success
  │  ├─ Pattern statistics updated
  │  ├─ Success count incremented
  │  ├─ Evaluate if now trusted
  │  └─ Continue
  │
  └─ Failure
     ├─ Rollback available
     ├─ Pattern marked untrusted
     ├─ Admin notified
     ├─ Root cause investigation
     └─ Return to approval-required

Phase 7C: Auto-Executed (Future)
  ↓
[Real-time monitoring]
  ├─ Success
  │  ├─ Pattern statistics updated
  │  ├─ Continue monitoring
  │  └─ Confirm trust maintained
  │
  └─ Anomaly Detected
     ├─ Immediate rollback triggered
     ├─ Pattern marked for review
     ├─ Admin notified
     └─ Return to approval-required
```

---

## Implementation Roadmap

### Phase 7C Checkpoint 1: Pattern Registry
- [ ] Design pattern registry schema
- [ ] Implement pattern matching logic
- [ ] Implement pattern trust scoring
- [ ] Create registry initialization from Phase 7B history
- [ ] Test pattern matching against Phase 7B execution records

### Phase 7C Checkpoint 2: Execution Decision Logic
- [ ] Implement decision tree
- [ ] Add confidence threshold checking
- [ ] Add region checking
- [ ] Add constraint validation
- [ ] Test against simulated recommendations

### Phase 7C Checkpoint 3: Auto-Execution Implementation
- [ ] Implement auto-execute path
- [ ] Add real-time monitoring
- [ ] Implement immediate rollback
- [ ] Add execution logging
- [ ] Test with Phase 7B patterns

### Phase 7C Checkpoint 4: Feedback & Adaptation
- [ ] Implement pattern statistics updating
- [ ] Implement trust score recalculation
- [ ] Add anomaly detection
- [ ] Add pattern downgrade logic
- [ ] Test with simulated failures

### Phase 7C Checkpoint 5: Validation & Rollout
- [ ] Comprehensive testing
- [ ] Safety property validation
- [ ] Performance benchmarking
- [ ] Documentation and user guide
- [ ] Production readiness assessment

---

## Comparison: Phase 7B vs Phase 7C

| Aspect | Phase 7B | Phase 7C |
|--------|----------|---------|
| **Recommendation** | Phase 7A-generated | Phase 7A-generated |
| **Known patterns** | All require approval | Trusted patterns auto-execute |
| **Novel patterns** | Require approval | Require approval |
| **Critical region** | Require approval | Always require approval |
| **Safe region (A-C)** | Require approval | Auto-execute if trusted |
| **Human involvement** | Always required | Required for novel/critical |
| **Execution speed** | Slower (manual step) | Faster for trusted patterns |
| **Audit trail** | Complete | Complete |
| **Rollback** | Always available | Always available |
| **Risk profile** | Lower | Higher (but constrained) |
| **Operational overhead** | Higher | Lower for repeated patterns |

---

## Risk Assessment

### Identified Risks and Mitigations

| Risk | Severity | Mitigation |
|------|----------|-----------|
| Pattern misclassification | High | Strict matching logic; manual review of near-matches |
| False trust assignment | High | High threshold (95% success); continuous monitoring |
| Cascading failures | Medium | Single-case-only constraint; immediate rollback |
| Trust erosion | Medium | Continuous monitoring; downgrade on any failure |
| Operator override | Medium | Cannot override constraints; audit trail mandatory |
| Novel pattern leaks | Low | Classification step before decision tree |

### Failure Modes

```
Failure Mode 1: Pattern executes but task fails
  Mitigation: Rollback available; pattern marked untrusted

Failure Mode 2: Pattern matches incorrectly
  Mitigation: Boundary conditions checked; narrow matching

Failure Mode 3: Trust score corrupted
  Mitigation: Immutable audit trail; can recalculate from logs

Failure Mode 4: Operator bypasses approval
  Mitigation: Cannot happen (constraints enforced in code)

Failure Mode 5: Cascade of auto-executions fails
  Mitigation: Single-case-only constraint prevents cascades
```

---

## Readiness for Phase 7C

### Prerequisites Met

```
✓ Phase 7A complete and validated
  - Recommendations generated correctly
  - Non-interference confirmed
  - Boundary detection accurate

✓ Phase 7B complete and validated
  - Approval workflow functional
  - Audit trail operational
  - Rollback capability enabled

✓ Sufficient execution history available
  - Phase 7B provides >100 execution records (estimated)
  - Patterns emerging from Phase 7B runs
  - Trust scoring data available
```

### Data Available for Phase 7C

```
From Phase 7B Audit Trail:
  - 100+ execution records (estimated)
  - Success/failure data
  - Rollback history
  - Pattern statistics
  - Confidence scores
  - Region classifications
  - Action types

Initial Pattern Registry (from Phase 7B):
  - Safe region control changes (high success)
  - Low-complexity decompositions (varied)
  - Boundary region handling (varied)
```

### When to Proceed to Phase 7C

Phase 7C should proceed when:

```
1. Phase 7B has accumulated:
   - Minimum 100 total executions
   - At least 5 successful pattern repetitions
   - Success rate >90% in safe region
   - Zero critical safety issues

2. Pattern registry shows:
   - At least 3 patterns with >5 successful executions
   - At least 2 patterns with >95% success rate
   - Clear pattern emergence (not random)

3. Operational readiness:
   - Monitoring infrastructure ready
   - Rollback mechanisms tested
   - Admin notification system ready
   - Documentation complete
```

---

## Conclusion

Phase 7C represents a natural progression from observation-only (7A) → human-approved (7B) → semi-automatic (7C) control. By strictly limiting auto-execution to trusted patterns in the safe region, maintaining all audit and rollback capabilities, and preserving human oversight for novel or critical cases, Phase 7C can provide operational efficiency without compromising safety.

**Key Principle:** *Semi-automatic is not automatic. It is automatic-for-known-safe-patterns, with human oversight for everything else.*

---

**Status:** STRATEGY COMPLETE  
**Timeline:** Ready to proceed after Phase 7B reaches operational maturity (~100+ executions)  
**Safety:** All constraints designed; immutable; enforced in code
