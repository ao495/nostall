# CONTROL_LAYER_V02: Design Safeguards
## Auto-Tuning Guardrails Before Self-Healing

**Date:** 2026-04-29  
**Status:** REQUIRED SAFEGUARDS - v01 → v02 transition  
**Purpose:** Prevent v02 from learning from broken states

---

## Why Safeguards Are Essential

v02 will have **auto-tuning** capabilities:
- Adjust timeout thresholds dynamically
- Tune circuit failure thresholds (50% → 60%?)
- Adjust cooldown windows
- Modify fallback routing decisions

**Risk:** If auto-tuning learns while system is broken, it adapts to the broken state.

**Solution:** Hard guardrails that freeze all learning/adaptation when system health is poor.

---

## Core Principle

```
"Do not learn from broken states"

If health_score < 70:
  → Disable all auto-tuning
  → Freeze parameter changes
  → Log decision for audit
  
If decision == "STOP":
  → IMMEDIATE freeze
  → No adaptation for 24 hours
  → Require manual review to resume
```

---

## Guardrail 1: Health-Score Gate

### Rule
```python
def can_auto_tune(health_score: float, last_decision: str) -> bool:
    """Check if system is healthy enough to learn."""
    if last_decision == "stop":
        return False  # STOP is permanent freeze
    
    if health_score < 70:
        return False  # CAUTION/WARNING/CRITICAL/SEVERE
    
    return True  # HEALTHY/CAUTION above 70
```

### Thresholds

| Health Score | Status | Auto-Tune | Duration |
|--------------|--------|-----------|----------|
| >= 80 | HEALTHY | YES | Normal |
| 70-79 | CAUTION | YES | Slow rate |
| 50-69 | WARNING | NO | 24h pause |
| 20-49 | CRITICAL | NO | 72h pause |
| < 20 | SEVERE | NO | Manual reset |

### What Freezes

When `can_auto_tune() == False`:
- ❌ No timeout threshold adjustments
- ❌ No circuit failure threshold tuning
- ❌ No cooldown modifications
- ❌ No fallback routing changes
- ❌ No feedback loop learning

### What Still Works

When `can_auto_tune() == False`:
- ✓ Observation logging continues
- ✓ Circuit breaker logic continues
- ✓ Fallback routing continues
- ✓ Self-check reporting continues
- ✓ Escalation detection continues

---

## Guardrail 2: STOP Decision Freeze

### Rule

If `decision == "STOP"`:

```python
def apply_stop_freeze():
    """
    STOP is not a gentle pause.
    It's a full system freeze for manual intervention.
    """
    auto_tune_enabled = False
    parameter_changes_allowed = False
    fallback_routing_allowed = True  # Keep graceful degradation
    observation_logging_enabled = True
    
    # Freeze duration: 24 hours
    # Manual override: requires human decision + code change
    # Logging: every attempt to tune while frozen
```

### What Triggers STOP

Self-check detects:
- Escalation rate > 0 (any escalation = fallback gave up)
- Repeated fallback > 0 (any operation exhausted fallback)
- Silent degradation = true (fallback masking failure)
- Health score < 50 (CRITICAL or SEVERE)

### Manual Resume

To resume after STOP:

```
1. Staging team reads DECISION report
2. Identifies root cause
3. Files ticket with diagnosis
4. Dev team fixes root cause
5. Deploy fix + reset freeze flag
6. Resume with health_score validation
```

**No automatic resume from STOP.**

---

## Guardrail 3: Decision Logging

### What to Log

Every self-check decision must be logged:

```json
{
  "decision_id": "uuid",
  "timestamp": "2026-04-29T12:00:00Z",
  "health_score": 75,
  "decision": "continue",
  "status": "HEALTHY",
  "detected_patterns": [
    {"pattern": "healthy", "confidence": 1.0}
  ],
  "fallback_is_masking_failure": false,
  "can_auto_tune": true,
  "auto_tune_status": "enabled",
  "tuning_parameters": {
    "timeout_threshold_ms": 14000,
    "failure_threshold": 0.5,
    "cooldown_seconds": 60
  },
  "tuning_attempted": [],
  "tuning_rejected": [],
  "reason": "Health score >= 70, no critical patterns detected"
}
```

### Purpose

- **Audit trail:** Every tuning decision tracked
- **False positive detection:** Measure if CAUTION decisions were justified
- **v02 learning data:** What decisions led to good outcomes?
- **Compliance:** Show governance for changes

### Storage

```
logs/self_check_decisions_v01.jsonl
(one JSON per line, timestamped)
```

### Query Examples

```bash
# How often did we freeze due to STOP?
grep '"decision": "stop"' logs/self_check_decisions_v01.jsonl | wc -l

# What % of time was auto-tune disabled?
grep '"can_auto_tune": false' logs/self_check_decisions_v01.jsonl | wc -l

# False positive rate of CAUTION decisions
grep '"decision": "adjust"' logs/self_check_decisions_v01.jsonl | \
  next_line | grep 'health_score >= 75' | wc -l
```

---

## Guardrail 4: Parameter Change Validation

### Before Any Change

```python
def validate_parameter_change(
    param_name: str,
    old_value: float,
    new_value: float,
    health_score: float
) -> bool:
    """
    Validate that parameter change is safe.
    """
    # 1. Health gate (from Guardrail 1)
    if health_score < 70:
        log_rejection(f"Health score {health_score} < 70")
        return False
    
    # 2. Max delta check (prevent wild swings)
    max_pct_change = 0.1  # 10% max per change
    pct_change = abs(new_value - old_value) / old_value
    if pct_change > max_pct_change:
        log_rejection(f"Change {pct_change:.1%} > {max_pct_change:.1%}")
        return False
    
    # 3. Bounds check
    bounds = {
        "timeout_threshold_ms": (5000, 30000),
        "failure_threshold": (0.3, 0.8),
        "cooldown_seconds": (30, 300),
    }
    if param_name in bounds:
        min_val, max_val = bounds[param_name]
        if not (min_val <= new_value <= max_val):
            log_rejection(f"Out of bounds [{min_val}, {max_val}]")
            return False
    
    # 4. Rate limit (max 1 change per hour per parameter)
    last_change = get_last_parameter_change(param_name)
    if last_change < 3600:
        log_rejection("Rate limited: max 1 change/hour")
        return False
    
    return True
```

### Rejection Logging

Every rejected change logged:
```json
{
  "timestamp": "2026-04-29T12:00:00Z",
  "action": "parameter_change_rejected",
  "parameter": "timeout_threshold_ms",
  "attempted_change": {"old": 14000, "new": 12600},
  "reason": "Health score 65 < 70 (CAUTION)",
  "guardrail": "health_gate"
}
```

---

## Guardrail 5: Escalation as Kill Switch

### Definition

If `escalation_rate > 0`:

```
System has **determined that fallback is insufficient**.
This is the highest severity signal.

Auto-tune MUST NOT attempt to recover via parameter changes.
Must escalate to humans for decision.
```

### Action

```python
def handle_escalation_detected(escalation_rate: float):
    """
    If escalation happened, system gave up on fallback.
    Do NOT let auto-tune think it can fix this.
    """
    if escalation_rate > 0:
        # 1. Log with CRITICAL tag
        log(f"ESCALATION DETECTED: rate={escalation_rate}")
        
        # 2. Disable auto-tune
        auto_tune_enabled = False
        
        # 3. Alert ops team
        alert_ops("CONTROL_LAYER escalation triggered")
        
        # 4. Set decision to STOP (if not already)
        if decision != "stop":
            decision = "stop"
```

### Recovery

Escalation freeze can only be cleared by:
1. Root cause identified
2. Fix deployed
3. Health score recovers to >= 70
4. Manual override (with ticket)

---

## Implementation Checklist

Before v02 auto-tuning is enabled:

- [ ] Health-score gate implemented in auto_tune() function
- [ ] STOP decision sets auto_tune_enabled = false
- [ ] Decision logging added to self_check_v01
- [ ] Parameter change validation implemented
- [ ] Escalation detection triggers freeze
- [ ] Bounds checking on all parameters
- [ ] Rate limiting on parameter changes (1/hour)
- [ ] All rejections logged to decision_log
- [ ] Tests written for all guardrails
- [ ] Ops runbook updated with freeze procedures
- [ ] Manual resume process documented

---

## Test Coverage Required

```python
def test_guardrails():
    # Guardrail 1: Health gate
    assert not can_auto_tune(health_score=65)
    assert can_auto_tune(health_score=75)
    
    # Guardrail 2: STOP freeze
    assert not can_auto_tune(decision="stop")
    
    # Guardrail 3: Decision logging
    assert decision_log_written()
    assert decision_log_has_health_score()
    
    # Guardrail 4: Parameter validation
    assert not validate_change(old=14000, new=5000)  # >10%
    assert not validate_change(timeout=40000)  # > max
    assert validate_change(old=14000, new=13600)  # < 10%
    
    # Guardrail 5: Escalation freeze
    assert not can_auto_tune(escalation_rate=1)
```

---

## v02 Progression Criteria

Only proceed to auto-tuning if:

```
✓ All 5 safeguards implemented
✓ All guardrail tests passing
✓ Staging observation >= 3 days with health_score >= 70
✓ Decision log shows no false positives
✓ Ops team trained on freeze procedures
✓ Manual override process documented
✓ Escalation never happened (escalation_rate = 0)
```

If any safeguard fails during staging:
→ Fix root cause
→ Return to v01 (no auto-tune)
→ Extend staging observation

---

## Decision: Guardrails Are Mandatory

v02 cannot be deployed without these safeguards.

They are not "nice to have" - they are **load-bearing**.

They prevent learning from broken states, which is the core risk of self-healing systems.

---

**Status:** Required before v02  
**Owner:** Dev team  
**Validation:** Staging team (via CONTROL_LAYER_STAGING_SUCCESS_CRITERIA.md)
