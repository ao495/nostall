# CONTROL_LAYER_V01 Staging Runbook

**Purpose:** Validate CONTROL_LAYER_V01 behavior in staging environment before production deployment.

**Duration:** 1 week (observation period)

**Stakeholders:**
- Staging team (deployment + monitoring)
- Dev team (responds to issues)
- Ops team (escalation support)

---

## What We're Testing

CONTROL_LAYER_V01 is an **error classification + routing + escalation system** that:

1. **Classifies errors** (TIMEOUT, DNS_ERROR, SERVER_ERROR, etc.) from HTTP exceptions
2. **Opens circuits** when error_rate > 50% (rolls back after 60 seconds)
3. **Routes to fallback** operations (e.g., `summarize` → `code_fix`)
4. **Escalates** if consecutive fallbacks exceed threshold (default: 5)
5. **Logs everything** to `logs/routing_decisions_v01.jsonl` for analysis

**What we DON'T know yet:**
- Does fallback actually help in real staging traffic?
- Are circuits opening too often (false positives)?
- Do escalations fire, or is the fallback strategy sufficient?
- Are the metrics thresholds correct (50%, 5 consecutive)?

---

## 🤖 Self-Check Tool Overview

**What it is:**
- **NOT** a monitoring tool (just showing what's wrong)
- **YES** a decision engine (telling you what to do)

**What it does:**
```
Input: logs/routing_decisions_v01.jsonl (24h of observations)
        ↓
   [Auto-diagnosis]
        ↓
Output: 
  - Health Score (0-100)
  - Decision (Continue / Adjust / Stop)
  - Root causes (operation X, error type Y, duration Z)
  - Suggestions (5-10 actionable fixes)
  - Critical flags (is fallback masking failure?)
```

---

## How to Deploy

### Prerequisites

1. Code deployed to staging from commit: `control_layer_v01_fixed_with_selfcheck`
2. `logs/` directory exists with write permissions
3. Scripts available:
   - `scripts/build_control_layer_observation_metrics_v01.py` (6 core metrics)
   - `scripts/build_control_layer_self_check_v01.py` (decision engine)

### Initial Setup

```bash
# Verify observation log path exists
mkdir -p logs/

# Start clean (or preserve previous run for rollover analysis)
# touch logs/routing_decisions_v01.jsonl

# Verify self-check tool works
python scripts/build_control_layer_self_check_v01.py logs/routing_decisions_v01.jsonl
# (Will show "No logs found" at start, which is OK)
```

---

## Metrics: What to Watch

### Metric 1: Circuit Open Rate

**What it means:** How often circuits transition from CLOSED → OPEN

**How to check:**
```bash
python scripts/build_control_layer_observation_metrics_v01.py logs/routing_decisions_v01.jsonl
# Look for: circuit_open_rate.rate
```

| Threshold | Status | Action |
|-----------|--------|--------|
| < 5 opens/hour | [OK] | Continue |
| 5-20 opens/hour | [WARN] | Monitor error patterns |
| > 20 opens/hour | [ALERT] | Investigate + escalate |

**What to investigate if high:**
- Are operations genuinely failing, or is the 50% threshold too sensitive?
- Check error types by looking at logs: which operations trigger opens?
- Is traffic pattern unusual (load spike)?

---

### Metric 2: Fallback to code_fix Rate

**What it means:** What % of all requests use fallback routing

**How to check:**
```bash
# In metrics report: fallback_to_code_fix_rate.rate
```

| Threshold | Status | Action |
|-----------|--------|--------|
| < 5% | [OK] | System is mostly working |
| 5-15% | [WARN] | Fallback is frequent, watch metric 1 |
| > 15% | [ALERT] | Too much fallback, investigate |

**Expected behavior:**
- Should be very low in healthy staging (< 5%)
- If high, check if ops failures are actually happening or if thresholds are wrong

---

### Metric 3: Escalation Rate

**What it means:** How often escalation is triggered (consecutive fallbacks hit threshold)

**How to check:**
```bash
# In metrics report: escalation_rate.rate
```

| Threshold | Status | Action |
|-----------|--------|--------|
| 0 escalations | [OK] | Fallback strategy sufficient |
| 1-5 escalations | [WARN] | Fallback exhausted on some ops, check logs |
| > 5 escalations | [ALERT] | Escalation logic triggered too often |

**What it means if triggered:**
- Escalation = "we've fallbacked 5 times in a row and are giving up"
- This is a safety feature, not a failure (we're preventing infinite fallback loops)
- If it fires, check: did fallback actually help on the earlier attempts?

---

### Metric 4: Repeated Fallback Count (Threshold Breaches)

**What it means:** Times an operation exceeded 5 consecutive fallbacks

**How to check:**
```bash
# In metrics report: repeated_fallback_count.threshold_breaches
# Also check: repeated_fallback_count.max_consecutive_per_operation
```

| Threshold | Status | Action |
|-----------|--------|--------|
| 0 breaches | [OK] | Escalation logic working correctly |
| 1-3 breaches | [WARN] | Check if fallback destination was working |
| > 3 breaches | [ALERT] | Fallback strategy insufficient |

**What to check:**
- If operation X exceeds threshold 5 times, what was the fallback operation?
- Did fallback operation actually succeed, or did it also fail?
- (This will be metrics in v02 - fallback success tracking)

---

### Metric 5: False Positive Opens

**What it means:** Circuits that opened, then closed naturally (recovered without explicit recovery)

**How to check:**
```bash
# In metrics report: false_positive_opens.false_positives
```

| Threshold | Status | Action |
|-----------|--------|--------|
| < 5% of opens | [OK] | Thresholds are reasonable |
| 5-20% of opens | [WARN] | Some circuits open unnecessarily |
| > 20% of opens | [ALERT] | Threshold is too sensitive, flapping circuits |

**What it means:**
- False positive = circuit opened due to temporary error, then traffic recovered
- Low false positives = threshold (50%) is good
- High false positives = threshold should be higher or error window should be longer

---

### Metric 6: Recovery Success

**What it means:** Times circuits successfully returned to CLOSED state

**How to check:**
```bash
# In metrics report: recovery_success.total_recoveries
# Also check: recovery_success.by_operation
```

| Threshold | Status | Action |
|-----------|--------|--------|
| > 0 (if opens occurred) | [OK] | Circuit breaker is recovering |
| 0 (if many opens) | [ALERT] | Circuits not recovering, needs investigation |

**Expected pattern:**
- If circuit_open_rate = 10, recovery_success should be ~10
- If opens happen but no recoveries, circuit is stuck OPEN (bad)

---

## Daily Checklist

### Morning (Day 1-7) - Self-Check Workflow

**QUICK CHECK (5 minutes):**

```bash
# Step 1: Generate self-check report (automatic diagnosis)
python scripts/build_control_layer_self_check_v01.py logs/routing_decisions_v01.jsonl

# Output:
#  - Health Score 0-100
#  - Decision: Continue / Adjust / Stop
#  - Root causes + suggestions
#  - Critical flags (fallback_is_masking_failure)
```

**DECISION (1 minute):**

Look at the DECISION section in the report. It tells you exactly what to do:

```
[ ] Continue staging     ← health_score >= 70, no critical issues
[ ] Adjust configuration ← health_score 50-70, tuning needed
[ ] Stop and investigate ← health_score < 50, critical issues
```

**DETAILED REVIEW (if needed):**

If decision is "Adjust" or "Stop":
1. Read the "ISSUES DETECTED" section
2. Review "Suggested Actions" 
3. Check "fallback_is_masking_failure" flag
4. Report to dev team with the JSON report (self_check_report_v01.json)

---

**Old workflow (for reference):**
```
[ ] Check logs exist and have new entries
[ ] Run: python scripts/build_control_layer_observation_metrics_v01.py
[ ] Review all 6 metrics (copy-paste into daily_metrics.txt)
[ ] Check for any ALERT thresholds
[ ] If alerts: escalate to dev team immediately
```

**NEW workflow replaces this completely** - self-check tool does all the analysis.

### Each metric check

For each of the 6 metrics:
1. Read current value
2. Compare to threshold table above
3. If [OK]: continue
4. If [WARN]: note it, continue monitoring
5. If [ALERT]: stop staging, escalate

---

## Success Criteria

v01 passes staging observation if:

```
MUST HAVE (all true):
  [x] circuit_open_rate < 5 opens/hour
  [x] fallback_to_code_fix_rate < 5%
  [x] escalation_rate = 0 (no escalations triggered)
  [x] false_positive_opens < 5% of total opens
  [x] no crashes or errors in observation logging

SHOULD HAVE (majority true):
  [x] recovery_success > 0 (at least some recovery)
  [x] repeated_fallback_count.threshold_breaches = 0

ACCEPTABLE FOR v01 (known limitations):
  [x] error_rate always 100% (no success tracking - v01 design)
  [x] HALF_OPEN recovery doesn't work (unreachable code - v01 design)
  [x] fallback outcome not tracked (v02 feature)
```

---

## Failure Criteria (Stop & Escalate)

Stop staging and roll back if ANY of:

```
1. circuit_open_rate > 20 opens/hour
   → Indicates threshold too sensitive or real service issues

2. fallback_to_code_fix_rate > 15%
   → Too many operations using fallback

3. escalation_rate > 5 escalations/hour
   → Fallback strategy insufficient, escalation triggered too often

4. repeated_fallback_count.threshold_breaches > 5
   → Multiple operations hitting max consecutive fallbacks

5. Observation logging crashes or stops
   → Log file permission issues, missing fields, JSON errors

6. false_positive_opens > 50% of total opens
   → Circuit breaker is flapping, threshold too sensitive
```

**Escalation process:**
1. Screenshot all metrics
2. Collect last 100 lines of `logs/routing_decisions_v01.jsonl`
3. Tag dev team with report
4. Include example error logs showing the issue

---

## What to Do If Issues Arise

### Issue: circuit_open_rate too high

**Check:**
```bash
# Look at logs for which operations are opening
grep '"circuit_state": "open"' logs/routing_decisions_v01.jsonl | \
  python -c "import sys, json; [print(json.loads(line)['original_operation']) for line in sys.stdin]" | \
  sort | uniq -c | sort -rn
```

**Next steps:**
- Is that operation actually failing in staging?
- Or is the 50% threshold too low?
- Report to dev team with operation name + error types

### Issue: escalation_rate > 0

**Check:**
```bash
# Find which operations triggered escalation
grep 'ESCALATION' logs/routing_decisions_v01.jsonl | head -10
```

**What it means:**
- Escalation = "we fallbacked 5+ times, giving up"
- This is not a failure - it's the safety feature working
- But it means fallback strategy wasn't sufficient for that operation

**Next steps:**
- Check: what was the fallback target? Did it fail too?
- Report to dev team with operation + fallback chain

### Issue: repeated_fallback_count high

**Check:**
```bash
# Find max consecutive for each operation
python scripts/build_control_layer_observation_metrics_v01.py logs/routing_decisions_v01.jsonl | \
  grep -A5 "max_consecutive_per_operation"
```

**Next steps:**
- If operation X had 6 consecutive fallbacks, what was the target?
- Was target operation also failing?
- Report to dev team with specific operation chain

---

## Timeline

| Day | Activity | Owner |
|-----|----------|-------|
| 1 | Deploy, verify logging, establish baseline | Staging team |
| 2-4 | Daily metrics check, collect data | Staging team |
| 5-6 | Analyze patterns, escalate if needed | Staging team + Dev |
| 7 | Final report, decision on production | Dev + Ops |

---

## Handing Off Results

At end of week, provide report with:

```
1. All 6 metrics (final values)
2. Screenshot of build_control_layer_observation_metrics report
3. Any issues encountered (escalation_rate, opens, etc.)
4. Recommendation: READY for production / NEED v02 fix / BLOCKED
5. Log file for dev team analysis

Example report name:
  CONTROL_LAYER_V01_STAGING_REPORT_<date>.json
```

---

## v01 Known Limitations (Expected)

These are acceptable for staging observation:

1. **error_rate always 100%**
   - Circuit opens after first error (by design for v01)
   - Expected behavior, not a bug
   - v02 will add success tracking

2. **OPEN → HALF_OPEN transition doesn't work**
   - Unreachable code in circuit_breaker_v01.py (lines 144-181)
   - Recovery happens via 60-second cooldown timeout instead
   - Expected behavior, documented as v01 limitation

3. **Fallback outcome not tracked**
   - Logs show we tried fallback, but not if it succeeded
   - v02 will add fallback outcome field
   - For now, analyze via escalation_rate (if high, fallback failed)

---

## Contact & Escalation

- **Daily issues:** Report in #staging-control-layer Slack
- **Blocking issues:** Tag @dev-team with metrics report
- **Production readiness:** Meeting with dev + ops leads

---

## Checklist for Staging Team

Before starting:

- [ ] Commit `control_layer_v01_fixed` deployed
- [ ] `logs/` directory exists with write permissions
- [ ] `scripts/build_control_layer_observation_metrics_v01.py` available
- [ ] Understood the 6 metrics
- [ ] Understood success/failure thresholds
- [ ] Know how to escalate (with metrics + logs)

---

**v01 Staging Observation Status:** Ready to deploy

**Expected duration:** 1 week

**Next phase:** Production canary (if observation passes)
