# CONTROL_LAYER_V01: Staging Success Criteria
## Go/No-Go Decision Framework for Production Readiness

**Date:** 2026-04-29  
**Status:** Observation Phase Framework  
**Purpose:** Define clear success metrics for staging validation before production deployment

---

## Executive Summary

After v01 integration into staging, we observe for **7 days minimum**.

Each day, run the self-check tool and evaluate against these criteria.

**GO to production** if all GO conditions are met for 3 consecutive days.

**NO-GO / Extend staging** if any NO-GO condition is triggered.

---

## GO Conditions (All Must Be True)

### Condition 1: Health Score Sustained
```
health_score >= 70 for 3 consecutive days
Status: HEALTHY or CAUTION
Decision: "continue" or "adjust"
```

**What it means:** System is not broken. Self-check thinks it's safe to proceed.

**Check command:**
```bash
grep '"decision": "continue"' logs/self_check_decisions_v01.jsonl | \
  tail -3 | wc -l
# Should output: 3 (last 3 days all "continue")
```

### Condition 2: No Escalations Fired
```
escalation_rate = 0 throughout observation period
Count: 0 escalation events total
Pattern: escalation_fired never detected
```

**What it means:** No operation hit the fallback threshold (5 consecutive). Fallback strategy is sufficient.

**Check command:**
```bash
grep 'ESCALATION' logs/routing_decisions_v01.jsonl | wc -l
# Should output: 0
```

**If > 0:** Indicates fallback is not helping. Requires investigation before production.

### Condition 3: No Repeated Fallback Threshold Breaches
```
repeated_fallback_count.threshold_breaches = 0
Max consecutive per operation <= 4 (never hit 5)
```

**What it means:** No operation continuously fell back to the point of escalation.

**Check command:**
```bash
python scripts/build_control_layer_observation_metrics_v01.py logs/routing_decisions_v01.jsonl | \
  grep -A2 "max_consecutive_per_operation"
# All values should be <= 4
```

**If any > 4:** Operation exhausted fallback strategy. Production risk.

### Condition 4: Silent Degradation Not Masking
```
fallback_is_masking_failure = false in decision report
Silent degradation risk: 0 (no operations with >30% fallback)
```

**What it means:** Fallback is not hiding a broken primary operation.

**Check command:**
```bash
grep '"fallback_is_masking_failure": true' logs/self_check_decisions_v01.jsonl | wc -l
# Should output: 0
```

**If > 0:** System is silently degrading. Investigate which operation is broken before production.

### Condition 5: Circuit Behavior Reasonable
```
circuit_open_rate < 5 opens/hour (< 5% of requests)
Recovery success: > 0 (circuits recover when service improves)
False positive rate: < 20% (not flapping)
```

**Check command:**
```bash
python scripts/build_control_layer_observation_metrics_v01.py logs/routing_decisions_v01.jsonl | \
  grep -E "Total opens:|false_positives"
# circuit_open_rate should show < 120 opens over 24h (5/hr * 24)
# false_positive_opens should be < 20% of total opens
```

### Condition 6: Fallback Utilization Reasonable
```
fallback_to_code_fix_rate < 5% (system mostly working)
By operation: no single operation > 20% fallback rate
```

**What it means:** Not overrelying on fallback. System is actually healthy.

**Check command:**
```bash
python scripts/build_control_layer_observation_metrics_v01.py logs/routing_decisions_v01.jsonl | \
  grep -A2 "fallback_to_code_fix_rate"
# Rate should be < 0.05 (5%)
```

**If > 5%:** Either service has issues or threshold needs tuning.

---

## NO-GO Conditions (Any One Triggers Stop)

### NO-GO 1: STOP Decision Ever Appears
```
If decision == "stop" for any day → NO-GO (extend 3 more days)
health_score < 50
Status: CRITICAL or SEVERE
```

**Action:**
1. Stop staging immediately
2. Investigate root cause
3. File bug or create tuning ticket
4. Fix + redeploy
5. Restart 7-day observation

### NO-GO 2: Escalation Triggered
```
If escalation_rate > 0 at any point → NO-GO
Count: even 1 escalation = fallback failed
```

**Action:**
1. Extract logs for that escalation
2. Identify which operation exhausted fallback
3. Investigate why primary + fallback both failed
4. Options:
   - Add secondary fallback (if available)
   - Increase timeout (if TIMEOUT errors)
   - Increase failure threshold (if noisy)
   - Fix the underlying service

### NO-GO 3: Silent Degradation Detected
```
If fallback_is_masking_failure == true → NO-GO
If any operation has fallback_rate > 50% → NO-GO
```

**What it means:** System is silently routing around a broken operation.

**Action:**
1. Identify affected operation (from detection report)
2. Check if primary operation is actually down/slow
3. Options:
   - Fix primary operation
   - Disable that operation in config
   - Route differently
   - Add better monitoring

### NO-GO 4: Circuit Continuously Flapping
```
If false_positive_opens > 50% of total opens → NO-GO
Indicates: threshold too sensitive or environment too noisy
```

**Action:**
1. Increase failure threshold (50% → 60%)
2. Extend rolling window (5 min → 10 min)
3. Increase cooldown (60s → 120s)
4. Redeploy and restart observation

### NO-GO 5: Observation Logging Failure
```
If logs stop being written → NO-GO
If JSON parsing errors appear → NO-GO
If required fields missing → NO-GO
```

**Action:**
1. Check log file permissions
2. Check disk space
3. Verify pipeline is still running
4. Restart and resume

### NO-GO 6: Any Repeated Fallback Hit Threshold
```
If max_consecutive_per_operation > 4 for any operation → NO-GO
```

**What it means:** That operation's fallback strategy exhausted.

**Action:**
1. Add secondary fallback (if available)
2. Increase timeout
3. Disable if critical
4. File issue

---

## Decision Tree

```
Day 1-7 observation starts
    ↓
Each day: run self-check
    ↓
[STOP appears?] → NO-GO (extend 3 days, fix root cause)
[escalation > 0?] → NO-GO (extend 3 days, investigate)
[masking_failure = true?] → NO-GO (extend 3 days, fix primary)
[flapping > 50%?] → NO-GO (tune thresholds, restart)
[logging failed?] → NO-GO (fix logging, restart)
[breach > 4?] → NO-GO (add fallback, restart)
    ↓
[All conditions OK] → Check 3-day streak
    ↓
[3 consecutive days all OK?] → GO to production
[< 3 days] → Continue observing
```

---

## Daily Checklist (Staging Team)

**Every morning (Day 1-7+):**

```
[ ] Run self-check report
    python scripts/build_control_layer_self_check_v01.py logs/routing_decisions_v01.jsonl

[ ] Read DECISION section
    - Continue: all good, move to next item
    - Adjust: note it, continue monitoring
    - Stop: HALT, investigate

[ ] Check metrics report
    python scripts/build_control_layer_observation_metrics_v01.py logs/routing_decisions_v01.jsonl
    - circuit_open_rate: should be low
    - fallback_rate: should be < 5%
    - escalation_rate: should be 0
    - repeated_fallback: should be 0
    - false_positive: should be < 20% of opens

[ ] Log results
    date,health_score,decision,escalation_rate,fallback_rate > daily_log.csv

[ ] Alert if NO-GO
    If any NO-GO condition detected → Tag @dev-team
```

**Weekly summary (Day 7):**

```
[ ] Collect all 7 daily health scores
[ ] Check 3-day streak (last 3 days all >= 70)
[ ] Verify no NO-GO conditions
[ ] Generate final report
[ ] Make GO/NO-GO recommendation
[ ] File for decision meeting
```

---

## Report Template

**File:** `CONTROL_LAYER_V01_STAGING_REPORT_<date>.json`

```json
{
  "observation_period": "2026-04-29 to 2026-05-06",
  "decision": "GO" or "NO-GO",
  "reason": "...",
  "final_metrics": {
    "health_score_daily": [75, 78, 80, 82, 85, 88, 90],
    "escalation_rate": 0,
    "repeated_fallback_breaches": 0,
    "fallback_masking": false,
    "circuit_open_rate_avg": 2.5,
    "fallback_rate_avg": 0.02,
    "false_positive_pct": 0.15
  },
  "go_conditions": {
    "health_score_3day_streak": true,
    "no_escalations": true,
    "no_repeated_breaches": true,
    "no_masking": true,
    "circuit_reasonable": true,
    "fallback_reasonable": true
  },
  "no_go_conditions": {
    "stop_decision": false,
    "escalation_triggered": false,
    "masking_detected": false,
    "flapping_detected": false,
    "logging_failed": false,
    "breach_exceeded": false
  },
  "recommendation": "READY for production deployment",
  "next_phase": "Canary rollout to 5% traffic",
  "owner": "Staging team",
  "date": "2026-05-06"
}
```

---

## Success Looks Like

**Day 1-3:**
- health_score: 65-75 (CAUTION, getting used to load)
- decision: mostly "adjust"
- escalations: 0
- fallback_rate: 2-5%

**Day 4-7:**
- health_score: 75-90 (HEALTHY, stabilized)
- decision: "continue"
- escalations: 0
- fallback_rate: < 3%
- 3-day streak visible

**Final recommendation:**
```
Status: GO ✓
Confidence: HIGH
Decision: Proceed to production canary (5%)
Risk: LOW (no escalations, no masking, fallback reasonable)
```

---

## Failure Looks Like

**Any day:**
- STOP decision appears
- Escalation_rate > 0
- Fallback masking detected
- Any metric hits NO-GO threshold

**Final recommendation:**
```
Status: NO-GO
Confidence: MEDIUM
Decision: Extend observation 3 more days + fix issues
Root causes:
  - [Investigation results]
  - [Needed changes]
  - [Planned fixes]
  
Timeline: Fix by <date>, redeploy, restart observation
```

---

## Escalation Path

If NO-GO is triggered:

1. **Staging team** reads report, files ticket
2. **Dev team** investigates root cause
3. **Ops team** decides: tune config vs. fix code
4. **Timeline:** Fix + redeploy within 24-48h
5. **Resume:** Restart 7-day observation from Day 1

---

## Criteria Review

These are the **only metrics that matter** for staging success.

All other metrics (latency, throughput, cost) are **secondary**.

**Why:** We're validating the control layer works, not the full system performance.

---

## Sign-Off Required

Before production deployment:

- [ ] Staging team: sign off on report
- [ ] Dev team: verify root causes fixed (if NO-GO)
- [ ] Ops team: authorize production rollout
- [ ] Product: confirm risk acceptable

All three must approve. No exceptions.

---

**Status:** Ready for staging observation  
**Expected duration:** 7-14 days (1-2 weeks)  
**Next gate:** Production canary (5% traffic)
