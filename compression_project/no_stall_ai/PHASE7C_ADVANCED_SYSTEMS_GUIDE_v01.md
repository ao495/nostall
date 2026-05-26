# Phase 7C Advanced Operational Systems Guide v01

**Systems Added:** Trust Recovery, Cascading Failure Detection, Pressure Momentum  
**Architecture:** Operational Immune System for LLM Execution  
**Status:** Strategy Complete, Ready for Implementation  
**Date:** 2026-05-26

---

## System Overview

Three interconnected systems form the "operational immune system" for Phase 7C:

```
TrustDecayEvaluator (existing)
├─ Detects degradation signals
├─ Calculates decay_factor
└─ Routes to TRUSTED/WATCH/REVIEW/UNTRUST states
    │
    ├─→ TrustRecoveryEvaluator (NEW)
    │   └─ If stable: gradual trust restoration
    │
    ├─→ CascadingFailureDetector (NEW)
    │   └─ If cascade signals: stage-based escalation
    │
    └─→ PressureMomentumAnalyzer (NEW)
        └─ If acceleration: urgency-based routing
```

---

## System 1: Trust Recovery Dynamics

### Purpose
Patterns that degrade are not permanently distrusted. If conditions stabilize, trust can be gradually restored.

### How It Works

**Step 1: Recovery Condition Check**
```
evaluate_recovery(pattern):
    ✓ Last 10 executions below baseline × 1.2?
    ✓ No degradation signals in recent period?
    ✓ Pressure trend downward?
    → Ready for recovery
```

**Step 2: Incremental Restoration**
```
If ready:
    decay_factor_new = decay_factor_old + 0.05
    decay_factor_new = min(decay_factor_new, 1.0)
    effective_success_rate = success_rate × decay_factor_new
```

**Step 3: Status Transition**
```
decay_factor       Status       auto_execute
────────────────────────────────────────────
< 0.70            UNTRUST      false
0.70-0.85         REVIEW       false
0.85-0.95         WATCH        false (watch only)
0.95-0.99         WATCH        true (if no signals)
1.00              TRUSTED      true
```

### Execution Timeline Example

```
Day 1:    Normal operation
          P = 0.18, decay_factor = 1.0, effective = 0.95
          Status: TRUSTED, auto_execute = true

Day 2-3:  Pressure rises
          P = [0.22, 0.25, 0.28]
          decay_factor = 0.90 (signal: pressure_increasing)
          effective = 0.855
          Status: WATCH, auto_execute = false

Day 4-6:  Still elevated, variance increasing
          P = [0.30, 0.32, 0.33]
          degradation_signals = ["pressure_increasing", "variance_increasing"]
          decay_factor = 0.83 (0.90 × 0.92)
          Status: REVIEW, auto_execute = false

Day 7-10: Stabilizes below baseline
          P = [0.22, 0.20, 0.19, 0.18]
          No signals for 4 executions
          Recovery condition met!
          
Day 10:   Recovery cycle 1
          decay_factor: 0.83 → 0.88 (+0.05)
          effective_success_rate: 0.83 × 0.95 = 0.79 → 0.88 × 0.95 = 0.836
          Status: still WATCH (below 0.90)
          
Day 11:   Recovery cycle 2
          decay_factor: 0.88 → 0.93
          effective_success_rate: 0.883
          Status: still WATCH
          
Day 12:   Recovery cycle 3
          decay_factor: 0.93 → 0.98
          effective_success_rate: 0.931
          Status: TRUSTED (recovered!)
          auto_execute = true (restored)
```

### Key Properties
- **Incremental:** 5% per cycle prevents sudden restoration
- **Gated:** Requires 10 clean executions before starting
- **Monitored:** Any new signal resets recovery
- **Complete:** Full restoration to 1.0 decay_factor possible
- **Reversible:** Can degrade again if conditions change

---

## System 2: Cascading Failure Detection

### Purpose
Failures don't happen suddenly; they cascade through stages. Each stage is an intervention point.

### Four Stages

**Stage 1: Variance Spike** (Variance increasing > 0.02/step)
```
Signal: Output length volatility increasing
Impact: System making variable-sized responses
Action: WATCH (monitor, but not critical yet)
Next stage: If variance continues, system will increase retries
```

**Stage 2: Retry Frequency** (>15% of executions retry)
```
Signal: System attempting recovery repeatedly
Impact: Early timeout/failure responses
Action: WATCH→REVIEW (increase monitoring intensity)
Next stage: If retries continue, timeouts will accumulate
```

**Stage 3: Timeout Accumulation** (Timeout rate > 2× baseline)
```
Signal: System saturation - execution limits exceeded
Impact: Some tasks failing to complete
Action: REVIEW (require approval, investigate)
Next stage: If timeouts peak, rollbacks will become necessary
Interpretation: System is approaching capacity limits
```

**Stage 4: Rollback Cascade** (>5% rollbacks, CRITICAL)
```
Signal: System cannot recover - fallback to reset needed
Impact: Executions failing completely, recovery failing
Action: ESCALATE IMMEDIATELY (stop auto-execute, require approval)
Interpretation: System failure imminent - intervention required now
Time-critical: Next few executions could fail completely
```

### Detection Example Timeline

```
Execution 1-5:     Normal
                   variance: 0.08, timeout: 0%, rollback: 0%
                   Status: HEALTHY

Execution 6-10:    Variance increases
                   variance: [0.09, 0.10, 0.11, 0.12, 0.13]
                   Trend: +0.01/step → STAGE_1_VARIANCE detected
                   Action: Route to WATCH (increased monitoring)

Execution 11-15:   Variance stabilizes, retries increase
                   variance: stable ~0.12
                   retries: [0, 1, 1, 2, 2] → 60% retry rate
                   Trend: >15% → STAGE_2_RETRY detected
                   Action: Route to REVIEW (approval required)
                   Interpretation: System reacting to stress

Execution 16-20:   Retries plateau, timeouts appear
                   retries: high
                   timeouts: [0, 0, 0, 1, 1] → 20% timeout rate
                   Baseline: 5%, Current: 20% (4× baseline!)
                   Trend: >2× baseline → STAGE_3_TIMEOUT detected
                   Action: Escalate to REVIEW with urgency
                   Interpretation: System capacity exceeded

Execution 21-25:   Cascading failure begins
                   timeouts: [1, 1, 1, 1, 1] → 100% timeout
                   rollbacks: [1, 1, 0, 1, 1] → 80% rollback rate!
                   Trend: >5% rollback → STAGE_4_CRITICAL detected
                   Action: ESCALATE_IMMEDIATELY
                   Stop all auto-execute
                   Require human approval for any continuation
```

### Key Properties
- **Sequential:** Stages appear in order (not random jumps)
- **Observable:** Each stage has clear metrics
- **Graduated:** Earlier stages are warning, later stages are critical
- **Predictive:** Stage N predicts Stage N+1 will occur if not intervened
- **Reversible:** Catch early (Stage 1-2), system can recover

---

## System 3: Pressure Momentum Analysis

### Purpose
A system with slowly rising pressure may stabilize. But pressure *accelerating* upward will breach thresholds rapidly - intervene before crossing.

### Mathematical Approach

**Using Calculus:**
```
Pressure history:   [0.15, 0.18, 0.22, 0.27, 0.33]

Position (P):       current = 0.33

Velocity (dP/dt):   [0.03, 0.04, 0.05, 0.06]  ← getting faster
                    average = 0.045

Acceleration (d²P/dt²): [0.01, 0.01, 0.01]  ← consistent acceleration!
                        average = 0.01
```

**Interpretation:**
- **Position = 0.33:** Already in high region (P ≥ 0.30)
- **Velocity = 0.045:** Rising at 0.045 per step (significant)
- **Acceleration = 0.01:** Speed of rise is itself increasing (critical!)

```
Without acceleration context:
  "Pressure rising, needs monitoring"

With acceleration context:
  "Pressure rising AND accelerating upward
   → Will reach critical (P=0.75) in ~10 steps
   → URGENT: Escalate before crossing boundary"
```

### Risk Categories

| Status | Acceleration | Risk | Action |
|--------|--------------|------|--------|
| Accelerating ↑↑ | > 0.02 | CRITICAL | ESCALATE IMMEDIATELY |
| Accelerating ↑ | 0.01-0.02 | HIGH | REVIEW IMMEDIATELY |
| Increasing → | 0.00-0.01 | MEDIUM | MONITOR CLOSELY |
| Stable = | ~0.00 | LOW | CONTINUE MONITORING |
| Improving ↓ | < -0.01 | LOW | RECOVERY IN PROGRESS |

### Integration with Trust Decay

When momentum analysis detects acceleration:
```
if acceleration > 0.02:
    decay_factor *= 0.80  # Emergency reduction
    can_auto_execute = false
    status = ESCALATE
    urgency = IMMEDIATE
    reason = f"Pressure {position:.2f} accelerating at {acceleration:.3f}"
```

### Example: Predicting Phase Transition

```
Phase 6 found: C-D boundary at P ≈ 0.55

Without momentum:
  Current P = 0.50
  Status: "Approaching boundary, monitor"
  Action: Still in approval path
  
With momentum:
  Current P = 0.50
  Velocity = +0.05/step
  Acceleration = +0.01/step
  Projection: "Will reach 0.55 in 1 step, 0.75 in 5 steps"
  Status: ESCALATE_IMMEDIATELY
  Action: Decomposition required now, not later
```

### Key Properties
- **Predictive:** Catches acceleration before catastrophic rise
- **Quantitative:** Uses mathematical derivatives
- **Early warning:** Acts before boundary crossing
- **Differential:** Distinguishes slow-rise (safe) from accelerating-rise (dangerous)
- **Integrated:** Combines with trust decay for routing decisions

---

## System Integration

### Decision Flow with All Three Systems

```
[Pattern Execution Completed]
  ↓
[TrustDecayEvaluator]
  ├─ Calculate decay_factor
  ├─ Determine status (TRUSTED/WATCH/REVIEW/UNTRUST)
  └─ Effective success rate = success × decay
    │
    ├─→ Check: Is pattern in UNTRUST or REVIEW?
    │   ├─ YES → [CascadingFailureDetector]
    │   │        └─ Which stage? (1/2/3/4)
    │   │           ├─ Stage 1-2: WATCH
    │   │           ├─ Stage 3: REVIEW + INVESTIGATE
    │   │           └─ Stage 4: ESCALATE IMMEDIATELY
    │   │
    │   └─ NO → Continue to next check
    │
    ├─→ Check: Is pressure accelerating?
    │   [PressureMomentumAnalyzer]
    │   ├─ Calculate acceleration
    │   ├─ If accel > 0.02: Emergency decay × 0.80, ESCALATE
    │   ├─ If accel > 0.01: Add urgency to review
    │   └─ If accel < 0: Track recovery progress
    │
    └─→ Check: Can pattern recover?
        [TrustRecoveryEvaluator]
        ├─ If stable 10 execs: Begin gradual recovery
        ├─ +5% per cycle
        └─ Route to WATCH (monitoring only) until 0.90

[Final Routing Decision]
```

### Metrics to Track (Dashboard)

**Per Pattern:**
- Trust status and decay_factor
- Recent pressure history (chart)
- Cascade stage (if any)
- Momentum (position, velocity, acceleration)
- Recovery progress (if in recovery)
- Days in current status

**System-Wide:**
- Patterns in each status (TRUSTED/WATCH/REVIEW/UNTRUST)
- Average decay_factor across all patterns
- Cascade incidents (count per week)
- Recovery successes (patterns that recovered)
- False positives (escalated but recovered without intervention)

---

## Implementation Sequence

### Checkpoint 2b: Advanced Systems

1. **Implement TrustRecoveryEvaluator** (depends on TrustDecayEvaluator)
   - evaluate_recovery() method
   - apply_recovery() method
   - Status transition logging
   - Test: Pattern degrades, stabilizes, recovers

2. **Implement CascadingFailureDetector** (independent)
   - Stage detection (variance, retry, timeout, rollback)
   - Risk assessment per stage
   - Routing decisions
   - Test: Simulate cascade with Phase 6 synthetic data

3. **Implement PressureMomentumAnalyzer** (independent)
   - Velocity calculation (first derivative)
   - Acceleration calculation (second derivative)
   - Risk mapping
   - Integration with trust decay
   - Test: Detect acceleration before threshold breach

4. **Integration Testing**
   - TrustRecoveryEvaluator + CascadingFailureDetector (same pattern)
   - All three + TrustDecayEvaluator (complete system)
   - Scenario: Pattern degrades → detected by cascade → momentum shows acceleration → escalated → later recovers
   - Scenario: False positive (acceleration detected, but stabilizes before breach)

5. **Validation**
   - Test with Phase 6 historical data
   - Compare predictions to actual outcomes
   - Measure false positive/negative rates
   - Calibrate thresholds

---

## Safety Properties

### Maintained
- ✓ Auto-execute only in A-C safe region
- ✓ Single-case-only scope
- ✓ Rollback always available
- ✓ Complete audit trail (including recovery history)
- ✓ Human approval for critical/novel cases

### Enabled
- ✓ Early degradation detection (before failure)
- ✓ Stage-by-stage intervention points
- ✓ Acceleration-based urgency (before threshold breach)
- ✓ Recovery from transient degradation
- ✓ Continuous adaptive routing

---

## Conclusion

These three systems transform Phase 7C from a simple auto-execute layer into an **operational immune system**:

1. **TrustRecoveryEvaluator** enables graceful degradation and recovery
2. **CascadingFailureDetector** catches failure chains at early stages
3. **PressureMomentumAnalyzer** predicts future degradation from current trajectory

Together, they provide:
- **Prevention:** Catch problems before they cascade
- **Precision:** Stage-based intervention rather than binary decisions
- **Resilience:** Recovery from transient issues
- **Predictability:** Momentum analysis anticipates future state
- **Safety:** All existing constraints maintained while adding adaptive capability

---

**Ready for Phase 7C Checkpoint 2b Implementation**
