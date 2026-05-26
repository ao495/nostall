# Phase 7C Trust Decay System: Enhancement Summary v01

**Status:** STRATEGY ENHANCED & COMMITTED  
**Enhancement Date:** 2026-05-26  
**Scope:** Dynamic trust management for semi-automatic control

---

## What Was Added

### 1. Dynamic Trust Decay System

**Problem Solved:**
- Phase 7C originally used static trust (success_rate >= 0.95 = trusted)
- But a pattern with 95% success rate that is *degrading* is still risky
- Need to detect degradation *before* failures occur

**Solution:**
```
Pattern with stable 95% success rate:
  Trust Status: TRUSTED ✓
  decay_factor: 1.0
  effective_success_rate: 0.95
  
  After 5 more executions with increasing pressure:
  Recent pressures: [0.18, 0.20, 0.23, 0.25, 0.27]  ← upward trend
  Trust Status: WATCH ⚠
  decay_factor: 0.92  ← applied due to pressure_increasing signal
  effective_success_rate: 0.95 × 0.92 = 0.874
  Action: Require approval (falls below 0.90 threshold)
```

**Key Insight:**
Trust is continuous, not binary. A pattern's trustworthiness decays dynamically based on operational signals.

### 2. Extended Pattern Registry

**New Fields Added:**

```python
# Operational Baselines (from Phase 6)
pressure_baseline: float         # Normal expected pressure
pressure_std: float              # Normal variation
variance_baseline: float         # Expected variance
timeout_baseline: float          # Expected timeout rate
recovery_latency_baseline: float # Expected recovery time

# Recent History
recent_executions: List[ExecutionRecord]
pressure_history: List[float]
variance_history: List[float]
rollback_history: List[datetime]

# Degradation Signals
degradation_signals: List[str]
# e.g., ["pressure_increasing", "variance_spike", "rollback_frequency_up"]

# Dynamic Trust State
pressure_trend: float            # Linear regression slope
variance_trend: float            # Slope of variance over time
rollback_frequency: float        # Recent rollbacks / total
trust_decay_factor: float        # 0.70-1.0 multiplier
effective_success_rate: float    # success_rate × decay_factor
can_auto_execute: bool           # effective_success_rate >= 0.90

# Lifecycle
trust_status_history: List[{
    "timestamp": datetime,
    "status": str,          # TRUSTED, WATCH, REVIEW, UNTRUST
    "reason": str,
    "decay_factor": float
}]
```

### 3. TrustDecayEvaluator (Core Logic)

**How It Works:**

```python
def evaluate_pattern(pattern: PatternRecord) -> None:
    decay_factor = 1.0
    signals = []
    
    # 1. Pressure trend detection
    pressure_trend = calculate_trend(pattern.pressure_history[-20:])
    if pressure_trend > 0.05:  # Upward trend
        decay_factor *= 0.90
        signals.append("pressure_increasing")
    
    # 2. Variance trend detection
    variance_trend = calculate_trend(pattern.variance_history[-20:])
    if variance_trend > 0.02:
        decay_factor *= 0.92
        signals.append("variance_increasing")
    
    # 3. Rollback frequency
    recent_rollbacks = count_recent_rollbacks(pattern, days=1)
    rollback_freq = recent_rollbacks / len(pattern.recent_executions[-20:])
    if rollback_freq > 0.05:  # >5% rollbacks
        decay_factor *= 0.85
        signals.append("rollback_frequency_increasing")
    
    # 4. Timeout rate comparison
    recent_timeout_rate = count_timeouts / count_executions
    if recent_timeout_rate > pattern.timeout_baseline * 1.5:
        decay_factor *= 0.88
        signals.append("timeout_rate_increasing")
    
    # Update pattern
    pattern.decay_factor = max(decay_factor, 0.70)  # Don't decay below 0.70
    pattern.effective_success_rate = pattern.success_rate * decay_factor
    pattern.degradation_signals = signals
    
    # Determine status
    if pattern.effective_success_rate < 0.90:
        pattern.can_auto_execute = False
        pattern.trusted = False
        status = "UNTRUST"
    elif signals:
        status = "WATCH" if len(signals) == 1 else "REVIEW"
        pattern.can_auto_execute = (len(signals) <= 1)
    else:
        status = "TRUSTED"
        pattern.can_auto_execute = True
    
    # Log status transition
    pattern.trust_status_history.append({
        "timestamp": now(),
        "status": status,
        "reason": "; ".join(signals),
        "decay_factor": decay_factor
    })
```

**Decay Multipliers:**
- Pressure increasing: × 0.90
- Variance increasing: × 0.92
- Rollback frequency up: × 0.85
- Timeout rate rising: × 0.88

Applied sequentially, clamped minimum 0.70.

### 4. Pressure History Monitoring

**Early Warning System:**

```python
class PressureHistoryMonitor:
    def detect_trajectory(self) -> Dict:
        """Detect concerning patterns before failure"""
        
        # Acceleration analysis
        acceleration = calculate_second_derivative(pressure_history[-5:])
        
        warnings = []
        
        # Warning 1: Pressure accelerating upward
        if acceleration > 0.02:
            warnings.append({
                "type": "pressure_accelerating",
                "urgency": "medium"
            })
        
        # Warning 2: Approaching C-D boundary
        if 0.35 < current_pressure < 0.45:
            warnings.append({
                "type": "boundary_approaching",
                "urgency": "high"
            })
        
        # Warning 3: Recovery latency increasing
        if recovery_trend > 2.0:
            warnings.append({
                "type": "recovery_latency_increasing",
                "urgency": "medium"
            })
        
        return warnings
```

**Phase 6 Integration:**
Uses Phase 6's findings:
- Pressure 0.55-0.75 = C-D boundary (requires approval)
- Pressure >= 0.75 = critical region (escalate)
- Variance jump 2.3x = major signal
- Timeout jump 2.7x = major signal

### 5. Enhanced Execution Decision Logic

**Six-Point Decision Tree:**

```
Point 1: Confidence >= 0.70?        (gating)
Point 2: Region in ["A-C"]?          (safe region only)
Point 3: Pattern exists?             (known vs novel)
Point 4: Dynamic trust reevaluation  (NEW: decay calculation)
Point 5: Pressure trajectory check   (NEW: early warning)
Point 6: Effective success rate?     (NEW: decay-adjusted threshold)

Routes:
├─ TRUSTED (auto-execute)           if effective >= 0.95, no signals
├─ WATCH (require approval)          if 0.92 <= effective < 0.95 OR 1 signal
├─ REVIEW (require approval)         if 0.85 <= effective < 0.92 OR multiple signals
├─ UNTRUST (escalate)               if effective < 0.85 OR pressure_increasing
└─ NOVEL (require approval)         if pattern doesn't exist
```

**Key Change:**
Success rate is no longer the only criterion. Decay-adjusted effectiveness is.

---

## How It Prevents Failures

### Scenario 1: Pattern Begins to Degrade

```
Time 0-10:   P = 0.18, variance = 0.08, timeouts = 0%
            Status: TRUSTED, decay_factor = 1.0, effective = 0.95
            Action: AUTO_EXECUTE ✓

Time 11-20:  P = [0.18, 0.20, 0.22, 0.23]  ← trending up
            Status: WATCH, decay_factor = 0.90, effective = 0.855
            Action: REQUIRE_APPROVAL ⚠ (falls below 0.90)

Time 21-30:  P = [0.24, 0.26, 0.28, 0.29]  ← acceleration
            variance trending up
            Status: REVIEW, decay_factor = 0.85, effective = 0.805
            Signal: "boundary_approaching"
            Action: ESCALATE_FOR_REVIEW

Time 31-40:  Would have reached P = 0.55 (boundary)
            But Pattern 15 executions ago would have caught this
```

**Outcome:** Degradation detected at step 2, before reaching C-D boundary.

### Scenario 2: Recovery After Degradation

```
Status REVIEW with decay_factor = 0.85

Then:   - Pressure stabilizes (stops increasing)
        - Variance stabilizes
        - Rollbacks stop

After 5 clean executions:
        TrustDecayEvaluator re-runs
        No signals detected
        decay_factor returns to 1.0
        effective_success_rate = 0.95 again
        Status: back to TRUSTED
        Action: AUTO_EXECUTE resumes ✓

Pattern can recover trust if degradation was transient.
```

**Outcome:** System is adaptive, not permanently penalizing.

---

## Integration with Phase 6 Findings

### Phase 6 Provided These Thresholds:

```
Class A: variance 0.0, timeout 0%
Class B: variance 0.079, timeout 3.7%
Class C: variance 0.147, timeout 11.1%
Class D: variance 0.343, timeout 29.6%  ← Phase transition
Class E: variance 0.333, timeout 37%

These become pattern baselines in Phase 7C:
- Each new pattern gets Phase 6 equivalent baseline
- Decay triggers when recent metrics exceed baseline significantly
- Early warning at C-D boundary automatically
```

### Phase 6 Predictions → Phase 7C Constraints

```
"Variance precedes timeout"  →  Monitor variance trend first
"Recovery latency increases" →  Track recovery_latency_trend
"Output compression varies"  →  Part of quality_score monitoring
"Phase transition is real"   →  Region check prevents D-E auto-execute
"Control works in A-C"       →  Only auto-execute in A-C
```

---

## Safety Properties Maintained

All original Phase 7C safety constraints are preserved:

```
✓ Auto-execute only in A-C region
  Checked before Step 4 (decay evaluation)

✓ Single-case-only scope
  Enforced in constraint validation

✓ Rollback always available
  Monitored throughout execution lifecycle

✓ Human approval for novel/critical
  Required in REVIEW/UNTRUST paths

✓ Complete audit trail
  All trust transitions logged with reason

✓ No irreversible operations
  Rollback capability present

New addition:
✓ Dynamic trust prevents cascading failures
  Degradation detected early
```

---

## Implementation Readiness

### What's Needed for Phase 7C v1

**Code Components (7 checkpoints):**

1. ✓ Extended PatternRegistry (schema + storage)
2. ✓ TrustDecayEvaluator (decay logic)
3. ✓ PressureHistoryMonitor (trend detection)
4. ✓ Enhanced ExecutionDecisionTree (6-point routing)
5. ⏳ Auto-ExecutionMonitor (real-time anomaly detection)
6. ⏳ FeedbackLoop (pattern updates, trust recovery)
7. ⏳ Dashboard (visualize trust status, pressure trends)

**Data Needed:**

- Minimum 100 Phase 7B executions for pattern emergence
- Phase 6 baselines for each pattern class
- Pressure history for trend calculation
- Rollback statistics

**Testing Needs:**

- Unit test: TrustDecayEvaluator with synthetic degradation
- Unit test: PressureHistoryMonitor with Phase 6 data
- Integration test: All components together
- Scenario test: Recovery from degraded state
- Scenario test: Prevention of D-E cascade

---

## Key Metrics to Track

```
Per Pattern:
  - Effective success rate (success_rate × decay_factor)
  - Trust status transitions (when and why)
  - Degradation signals (which ones triggered)
  - Days since last trust reevaluation
  - Pressure trend (slope over 20 executions)
  - Variance trend (slope over 20 executions)
  - Rollback frequency (recent period)

System-Wide:
  - Patterns in TRUSTED status (can auto-execute)
  - Patterns in WATCH status (being monitored)
  - Patterns in REVIEW status (under investigation)
  - Patterns in UNTRUST status (downgraded)
  - Time to detect degradation (delta to failure point)
  - False positive rate (degradation alerts, no failure)
  - False negative rate (failures without prior alert)
```

---

## Conclusion

The trust decay system transforms Phase 7C from a simple auto-execute layer into an **adaptive middleware** that:

1. **Prevents failures** by detecting degradation early
2. **Maintains efficiency** by auto-executing stable patterns
3. **Respects boundaries** by enforcing region constraints
4. **Learns continuously** by updating pattern statistics
5. **Recovers gracefully** by allowing trust restoration

This aligns perfectly with the NoStall philosophy: **Safe driving support for LLM systems**, not control or forced automation.

---

**Status:** Ready for Phase 7C implementation  
**Next Step:** Begin Checkpoint 1-7 implementation with Phase 7B data
