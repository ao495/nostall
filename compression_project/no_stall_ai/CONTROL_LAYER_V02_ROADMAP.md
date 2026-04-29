# CONTROL_LAYER_V02: Self-Healing Roadmap
## Auto-Tuning Priorities & Implementation Sequence

**Date:** 2026-04-29  
**Status:** Planning phase (post-v01 staging validation)  
**Scope:** Self-healing auto-tuning features prioritized by safety & impact

---

## Guiding Principles

### 1. Safety First
```
Conservative tuning > aggressive adaptation
Never learn from broken states
All changes reversible and logged
Human oversight at every level
```

### 2. Measurable Impact
```
Only tune parameters that have clear metrics
Only adjust if metrics show change is beneficial
Only commit if change persists across multiple observations
```

### 3. Staged Rollout
```
v02.0 → v02.1 → v02.2 (not all at once)
Test each feature in staging before production
Monitor for 1 week post-deployment before next feature
```

---

## v02 Tuning Priorities (Ranked by Safety)

### Tier 1: SAFEST - Timeout Tuning (v02.0)

**Risk Level:** LOW  
**Safety:** Timeout adjustments are almost always safe (only affect latency, not correctness)  
**Implementation Effort:** MEDIUM  
**Expected Impact:** +10-15% latency improvement (fewer spurious TIMEOUT errors)

#### What It Does

Learns from timeout patterns and adjusts TIMEOUT_THRESHOLD_MS dynamically.

```
Current: hardcoded TIMEOUT_THRESHOLD_MS = 14000 (14 seconds)
Observation: 70% of timeouts happen at 14-16 seconds
Adjustment: Try TIMEOUT_THRESHOLD_MS = 16000 (±2 seconds)
Effect: Fewer false TIMEOUT errors while still catching real timeouts
```

#### How It Works

```python
def auto_tune_timeout(logs, current_threshold):
    """
    Analyze timeout patterns and suggest adjustment.
    Rule: +/- 2 seconds max per adjustment
    """
    timeout_latencies = [log['latency_ms'] for log in logs if classifier.is_timeout(log)]
    
    if len(timeout_latencies) > 10:  # Min sample size
        percentile_95 = percentile(timeout_latencies, 0.95)
        
        if percentile_95 > current_threshold:
            suggested = min(percentile_95, current_threshold + 2000)
            return {
                "action": "increase_timeout",
                "old": current_threshold,
                "new": suggested,
                "rationale": f"95th percentile of timeouts: {percentile_95}ms"
            }
    
    return {"action": "no_change"}
```

#### Success Metrics

- ✓ Timeout error rate decreases by 20%+
- ✓ No increase in actual cascading failures
- ✓ Latency improvement is consistent across days

#### Rollback Plan

```
If timeout errors increase OR cascades increase:
  → Revert to TIMEOUT_THRESHOLD_MS = 14000
  → Wait 3 days
  → Retry with smaller adjustment (+1 second instead of +2)
```

#### Implementation Checklist

- [ ] analyze_timeout_patterns() function
- [ ] suggest_timeout_adjustment() logic
- [ ] Guardrails: max ±2 second per change, min 10 samples
- [ ] Tests: pattern detection, boundary conditions
- [ ] Logging: every suggestion + acceptance/rejection
- [ ] Rollback: automatic if error rate increases

---

### Tier 2: SAFE - Circuit Failure Threshold Tuning (v02.1)

**Risk Level:** MEDIUM  
**Safety:** Affects circuit openings (medium impact)  
**Implementation Effort:** MEDIUM  
**Expected Impact:** +5-10% reduction in spurious circuit opens

#### What It Does

Adjusts circuit failure threshold from 50% to 60% if justified by data.

```
Current: Circuit opens if error_rate > 50%
Observation: 60% false positives (opens unnecessarily)
Adjustment: Try failure_threshold = 60% (higher bar to open)
Effect: Fewer false circuit opens while still protecting against cascades
```

#### How It Works

```python
def auto_tune_failure_threshold(metrics, current_threshold):
    """
    Adjust failure threshold based on false positive rate.
    Rule: only increase if false_positive_rate > 30%
    Rule: max change 10 percentage points (50% → 60%)
    """
    if metrics['false_positive_opens'] / metrics['total_opens'] > 0.3:
        suggested = min(current_threshold + 0.10, 0.80)  # Cap at 80%
        return {
            "action": "increase_threshold",
            "old": current_threshold,
            "new": suggested,
            "rationale": f"False positive rate: {fp_rate:.1%}"
        }
    
    return {"action": "no_change"}
```

#### Success Metrics

- ✓ False positive open rate decreases from 30%+ to < 15%
- ✓ Real errors still trigger circuit opening
- ✓ Escalation rate remains 0

#### Rollback Plan

```
If escalation_rate > 0 OR health_score drops:
  → Revert to failure_threshold = 50%
  → Investigate root cause
  → Wait 5 days before retry
```

#### Implementation Checklist

- [ ] Analyze false positive patterns
- [ ] Suggest threshold adjustment logic
- [ ] Guardrails: max +10%, min 100 circuit opens
- [ ] Tests: false positive detection, rollback
- [ ] Logging: every threshold change + impact
- [ ] Rollback: automatic if escalation appears

---

### Tier 3: MODERATE - Cooldown Tuning (v02.1)

**Risk Level:** MEDIUM  
**Safety:** Affects circuit recovery speed (medium impact)  
**Implementation Effort:** LOW  
**Expected Impact:** +5% faster recovery when services stabilize

#### What It Does

Adjusts circuit cooldown window from 60 seconds based on recovery patterns.

```
Current: cooldown_seconds = 60
Observation: Circuits recover within 30 seconds 80% of the time
Adjustment: Try cooldown = 45 seconds (faster recovery)
Effect: Faster return to normal operation while avoiding premature reopens
```

#### How It Works

```python
def auto_tune_cooldown(metrics, current_cooldown):
    """
    Adjust cooldown based on recovery timing.
    Rule: only decrease if most recoveries happen well before timeout
    Rule: min 30s, max 120s
    """
    if metrics['recovery_success'] > 10:  # Min recoveries to analyze
        recovery_times = analyze_recovery_times(logs)
        percentile_75 = percentile(recovery_times, 0.75)
        
        if percentile_75 < current_cooldown * 0.6:  # Recoveries fast
            suggested = max(percentile_75 * 1.2, 30)
            return {
                "action": "decrease_cooldown",
                "old": current_cooldown,
                "new": suggested,
                "rationale": f"75th percentile recovery: {percentile_75}s"
            }
    
    return {"action": "no_change"}
```

#### Success Metrics

- ✓ Recovery time (OPEN→CLOSED) decreases by 15%+
- ✓ Circuit openings don't increase
- ✓ No new escalations appear

#### Rollback Plan

```
If circuit_open_rate increases by 20%+:
  → Revert to cooldown_seconds = 60
  → Investigate why fast cooldown caused issues
```

---

### Tier 4: RISKY - Fallback Route Changes (v02.2+)

**Risk Level:** HIGH  
**Safety:** Changes routing logic (high impact)  
**Implementation Effort:** HIGH  
**Expected Impact:** +20-30% fallback success (but risky)

#### What It Does

Dynamically modifies fallback routing based on historical success.

```
Current: summarize → code_fix (hardcoded)
Observation: code_fix fails 40% of time for certain error types
Adjustment: Try alternative fallback for those errors
Effect: Better fallback outcomes, higher success rate
```

#### Why It's Risky

- If alternative fallback is even worse, cascades
- Changes are not obviously reversible mid-request
- Requires more sophisticated testing

#### Implementation Checklist (Post-v02.1)

- [ ] Track fallback outcome (success/failure)
- [ ] Correlate outcomes with error types
- [ ] Identify secondary fallback candidates
- [ ] Test alternatives in staging for 1+ weeks
- [ ] Implement gradual rollout (5% → 25% → 100%)
- [ ] Automatic rollback if success rate drops

#### Success Criteria for v02.2

Must meet ALL:
- ✓ Fallback success rate > 50%
- ✓ Escalation rate = 0
- ✓ Health score >= 80
- ✓ 1+ week stable data

---

## Implementation Timeline

### Phase 1: Foundation (Required before ANY v02 feature)
**Duration:** 1 week  
**Blocker:** Complete before v02.0 starts

```
[ ] All 5 safeguards implemented (CONTROL_LAYER_V02_DESIGN_SAFEGUARDS.md)
[ ] Decision logging added (Phase B)
[ ] Silent degradation enhancement (Phase C)
[ ] All tests passing
[ ] Staging observation >= 3 days successful
```

### Phase 2: v02.0 - Timeout Tuning
**Duration:** 2 weeks  
**Start:** After Phase 1 complete

**Week 1 (Staging):**
```
Day 1-3: Deploy timeout analyzer
Day 4-7: Collect timeout patterns
Day 8-14: Test suggested adjustments in staging
```

**Week 2 (Production Canary):**
```
Day 1-3: 5% traffic with timeout tuning enabled
Day 4-7: 25% traffic
Day 8+: 100% traffic if metrics good
```

**Success Criteria:**
- ✓ Timeout error rate decreases 20%+
- ✓ No increase in cascading failures
- ✓ Health score >= 80

### Phase 3: v02.1 - Failure Threshold + Cooldown
**Duration:** 2 weeks  
**Start:** After v02.0 successful (week 2 complete)

Same timeline, but two features in parallel:
- Failure threshold tuning
- Cooldown adjustment

**Success Criteria:**
- ✓ False positive rate drops to < 15%
- ✓ Escalation rate remains 0
- ✓ Health score >= 85

### Phase 4: v02.2 - Fallback Routes
**Duration:** 3-4 weeks  
**Start:** After v02.1 successful

More conservative due to higher risk.

**Success Criteria:**
- ✓ Fallback success rate > 50%
- ✓ Escalation rate = 0
- ✓ Health score >= 80
- ✓ 1+ week stable

---

## Decision Gates Between Phases

### Gate 1: v02.0 → v02.1
**Decision Point:** End of v02.0 canary (week 2)

**GO if:**
- ✓ Timeout errors reduced 20%+
- ✓ No cascading failures
- ✓ Health score >= 80 for all 3 days
- ✓ Escalation rate = 0

**NO-GO if:**
- ✗ Any metric fails criteria
- ✗ New pattern detected (flapping, masking, etc.)
- ✗ Manual rollback triggered

**Action if NO-GO:**
→ Revert v02.0  
→ Investigate root cause  
→ Fix + redeploy  
→ Restart timing

### Gate 2: v02.1 → v02.2
**Decision Point:** End of v02.1 canary

More strict due to higher complexity.

**GO if:**
- ✓ All v02.1 metrics good
- ✓ Health score >= 85 (not just 80)
- ✓ 5+ days of stable data
- ✓ Escalation rate = 0
- ✓ New fallback outcome tracking ready

**NO-GO if:**
- ✗ Any metric below criteria
- ✗ False positive rate > 20%
- ✗ Any escalation event

**Action if NO-GO:**
→ Pause v02 advancement  
→ Run diagnostic week  
→ Fix + redeploy v02.1  
→ Restart clock

---

## Metrics Dashboard (v02)

Track across all phases:

| Metric | Good | Acceptable | Trigger Rollback |
|--------|------|-----------|------------------|
| Timeout error rate | < 2% | 2-5% | > 5% |
| Circuit opens/hr | < 5 | 5-10 | > 10 |
| Escalations | 0 | 0 | > 0 (immediate) |
| Health score | >= 80 | 70-79 | < 50 |
| Fallback success | > 50% | 30-50% | < 30% |
| False positive % | < 15% | 15-30% | > 30% |

---

## Rollback Procedures

### Quick Rollback (same day)

```
If any NO-GO metric triggered:

1. Identify which v02 feature caused it
2. Disable that feature immediately
3. Revert parameter to previous value
4. Log rollback decision
5. Alert team

Disable command:
  config.auto_tune_timeout_enabled = false
  config.auto_tune_threshold_enabled = false
  config.auto_tune_cooldown_enabled = false
```

### Extended Rollback (full v02 off)

```
If multiple metrics bad or unclear root cause:

1. Disable ALL v02 features
2. Fall back to v01 (hardcoded params)
3. Run diagnostic for 24-48 hours
4. Identify root cause
5. Plan fix + redeploy
```

---

## Monitoring & Alerting (v02)

New alerting rules required:

```
Alert if:
  - auto_tune_rejection_rate > 10% (guardrails triggering too often)
  - parameter_change_delta > expected_range (drift)
  - decision_log.decision == "stop" (system thinks it's broken)
  - escalation_rate > 0 (fallback gave up)
  - health_score drops > 20 points (sharp degradation)
```

---

## No-Go Scenarios

### Scenario 1: Timeout Tuning Makes Things Worse

```
Deploy v02.0, timeout increases to 16s.
Result: Timeout errors increase (should decrease).

Action:
  1. Revert timeout = 14s immediately
  2. Investigate: Why did higher threshold make it worse?
  3. Options:
     - Timeout threshold wasn't the issue (look elsewhere)
     - Service is fundamentally broken (not v02 fault)
     - Adjustment was correct but wrong time to deploy

  4. v02.0 is CANCELLED, stay on v01
```

### Scenario 2: Fallback Routes Create Cascades

```
Deploy v02.2 fallback changes.
Result: Escalation rate jumps to 5+ per day.

Action:
  1. Revert to original fallback routes immediately
  2. Investigate: Why did new route make it worse?
  3. Possible causes:
     - Secondary fallback is worse than code_fix
     - Error pattern changed, invalidating assumptions
     - Didn't account for error type correlation

  4. v02.2 is DELAYED, requires deeper analysis
```

---

## Success Definition for v02

v02 is successful if:

```
✓ All phases complete (v02.0, v02.1, v02.2)
✓ At least one auto-tuning feature in production
✓ Health score maintained >= 80
✓ Escalation rate = 0 throughout
✓ At least 10% improvement in primary metric
✓ Zero unplanned rollbacks
```

---

## Contingency: If v02 is Too Risky

If during Phase 1 (foundation) we discover:
- Safeguards are insufficient
- Decision logging can't be trusted
- Silent degradation detection unreliable

Then: **Cancel v02 entirely**

Outcome:
- Stay on v01 long-term
- v01 is production-ready, performant, stable
- Plan v2.0 (new design, different approach) for next year

This is not failure - it's learning that the approach won't work safely.

---

## Sign-Off

v02 features require approval at each gate:

- [ ] Phase 1 complete (safeguards + logging)
- [ ] Staging validation >= 3 days successful
- [ ] v02.0 approved by: Ops + Dev + Product
- [ ] v02.1 approved by: Ops + Dev + Product
- [ ] v02.2 approved by: Ops + Dev + Product (strictest gate)

Each approval is **specific to that phase**.

Previous approval does not imply approval of next phase.

---

**Status:** v02 Planning Phase  
**Next Action:** Complete Phase 1 safeguards + staging validation  
**Expected v02.0 Start:** Week of 2026-05-13 (if Phase 1 successful)  
**Conservative Timeline:** v02 features full deployment by 2026-07-01
