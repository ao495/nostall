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

## Execution Decision Logic (Enhanced with Trust Decay)

### Updated Decision Tree

```
[Phase 7A Recommendation Generated]
  ↓
[1. Check Confidence]
  - confidence_score >= 0.70? 
    ├─ YES → Continue to [2]
    └─ NO  → ESCALATE (human review)

[2. Check Region]
  - Is region in ["A-C"] (safe)?
    ├─ NO  (D-E or boundary) → ESCALATE_TO_APPROVAL
    └─ YES → Continue to [3]

[3. Check Pattern Registry]
  - Is this a known pattern?
    ├─ NO  → NOVEL (require approval, record for learning)
    └─ YES → Continue to [4]

[4. Reevaluate Pattern Trust (Dynamic)]
  - Call TrustDecayEvaluator.evaluate_pattern()
  - Update: decay_factor, effective_success_rate, can_auto_execute
  - Check degradation_signals
  
  Pattern Status After Reevaluation:
    ├─ TRUSTED: effective_rate >= 0.95, no signals
    │   → Continue to [5] (Consider auto-execute)
    │
    ├─ WATCH: effective_rate 0.92-0.95 OR minor signals
    │   → MONITOR_PATH (require approval, add to watch list)
    │
    ├─ REVIEW: effective_rate 0.85-0.92 OR multiple signals
    │   → REVIEW_PATH (require approval, investigate)
    │
    └─ UNTRUST: effective_rate < 0.85
        → ESCALATE (human review, pattern downgrade)

[5a. TRUSTED Path → Check Pressure Trajectory]
  - Call PressureHistoryMonitor.detect_trajectory()
  - Any high-urgency warnings?
    ├─ YES → Downgrade to WATCH_PATH
    └─ NO  → Continue to [5b]

[5b. Auto-Execute Decision]
  - Can execute if:
    ✓ effective_success_rate >= 0.95
    ✓ no degradation_signals
    ✓ pressure_trajectory stable or improving
    ✓ region is A-C
    ✓ action_type in AUTO_EXECUTE_ACTIONS
    ✓ execution_scope = single_case_only
  
  Then:
    - AUTO_EXECUTE
    - Log execution immediately
    - Monitor in real-time
    - Rollback available

[6. Post-Execution]
  - Update pattern statistics
  - Check for execution anomalies
  - Update pressure history
  - Recalculate decay_factor
  - Check if trust status changed
  - If degradation detected: downgrade pattern
  - If improving: potentially upgrade pattern
```

### Enhanced Pseudocode Implementation

```python
def decide_execution_path(recommendation, pattern_registry, pressure_monitor):
    """
    Determine execution path with dynamic trust decay
    Returns: TRUSTED, WATCH, REVIEW, UNTRUST, NOVEL, ESCALATE
    """
    
    # Step 1: Check confidence threshold
    if recommendation.confidence < 0.70:
        return RouteDecision.ESCALATE
    
    # Step 2: Check region (safe region only for auto)
    if recommendation.operational_region not in ["A-C"]:
        return RouteDecision.REQUIRE_APPROVAL
    
    # Step 3: Find matching pattern
    pattern = pattern_registry.find_matching_pattern(
        region=recommendation.operational_region,
        pressure=recommendation.pressure_score,
        task_class=recommendation.estimated_class,
        action_type=recommendation.action_type
    )
    
    if pattern is None:
        # Novel pattern
        return RouteDecision.NOVEL_REQUIRE_APPROVAL
    
    # Step 4: Reevaluate pattern trust with decay
    TrustDecayEvaluator.evaluate_pattern(pattern)
    
    # Determine route based on effective success rate and status
    if pattern.effective_success_rate < 0.85 or pattern.degradation_signals:
        if "pressure_increasing" in pattern.degradation_signals:
            return RouteDecision.ESCALATE
        else:
            return RouteDecision.REVIEW_PATH
    
    # Step 5: Check pressure trajectory
    trajectory = pressure_monitor.detect_trajectory()
    if trajectory["warnings"]:
        for warning in trajectory["warnings"]:
            if warning["urgency"] == "high":
                return RouteDecision.ESCALATE
        return RouteDecision.WATCH_PATH
    
    # Step 5b: Final auto-execute check
    can_auto_execute = (
        pattern.can_auto_execute and
        pattern.effective_success_rate >= 0.95 and
        pattern.degradation_signals == [] and
        recommendation.action_type in AUTO_EXECUTE_ACTIONS and
        recommendation.operational_region == "A-C"
    )
    
    if can_auto_execute:
        return RouteDecision.AUTO_EXECUTE
    else:
        if pattern.effective_success_rate >= 0.92:
            return RouteDecision.WATCH_PATH
        else:
            return RouteDecision.REVIEW_PATH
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

## Dynamic Trust Decay System

### Core Principle

Trust is not binary or static. A pattern that has been successful may show degradation signals (rising pressure, increasing variance, rollback frequency). Phase 7C must detect these early and dynamically adjust trust before failures occur.

```
Pattern Status Over Time:

Time 0-10:  [TRUSTED] ✓ stable execution
            success: 10/10, pressure: 0.18 ± 0.02

Time 11-20: [WATCH]   ⚠ slight pressure increase
            success: 9/10, pressure: 0.22 ± 0.05
            signal: pressure_increasing
            decay_factor: 0.92

Time 21-30: [REVIEW]  ⚠ degradation signals
            success: 7/10, pressure: 0.28 ± 0.08
            signals: pressure_increasing, variance_spike, rollback_needed
            decay_factor: 0.85
            effective_success_rate: 0.95 × 0.85 = 0.81

Time 31-40: [UNTRUST] ✗ below threshold
            success: 5/12, effective_rate: 0.42
            action: auto_execute = false
            route back to: require_approval
```

### Extended Pattern Registry Schema

```python
@dataclass
class PatternRecord:
    """Enhanced pattern with dynamic trust management"""
    
    # Identity
    pattern_id: str
    description: str
    trigger_condition: Dict
    action: Dict
    
    # Static Performance Metrics
    execution_count: int
    success_count: int
    success_rate: float              # success_count / execution_count
    rollback_count: int
    confidence_score: float
    
    # NEW: Operational Baseline (from Phase 6)
    pressure_baseline: float         # Normal expected pressure for this pattern
    pressure_std: float              # Standard deviation (normal variance)
    variance_baseline: float         # Expected output variance
    timeout_baseline: float          # Expected timeout rate
    recovery_latency_baseline: float # Expected recovery time
    
    # NEW: Recent History (for degradation detection)
    recent_executions: List[ExecutionRecord]  # Last 20 executions
    pressure_history: List[float]             # Recent pressure scores
    variance_history: List[float]             # Recent variance measurements
    rollback_history: List[datetime]          # When rollbacks occurred
    
    # NEW: Degradation Signals
    degradation_signals: List[str]   # Reasons pattern should be downgraded
    # e.g., ["pressure_increasing", "variance_spike", "rollback_frequency_up"]
    
    # NEW: Pressure Trend Analysis
    pressure_trend: float            # Linear regression slope (-0.1 to +0.1)
    # negative = improving, positive = degrading
    variance_trend: float            # Same for variance
    rollback_frequency: float        # Recent rollbacks / total recent execs
    
    # NEW: Dynamic Trust State
    trust_decay_factor: float        # 0.70 to 1.0 (multiplier on success_rate)
    effective_success_rate: float    # success_rate * trust_decay_factor
    can_auto_execute: bool           # effective_success_rate >= 0.90 threshold
    trusted: bool                    # Original trust status
    
    # NEW: Life Cycle Management
    first_execution: datetime
    last_execution: datetime
    last_trust_reevaluation: datetime
    trust_status_history: List[{     # Track trust status changes
        "timestamp": datetime,
        "status": str,               # TRUSTED, WATCH, REVIEW, UNTRUST
        "reason": str,
        "decay_factor": float
    }]
```

### Trust Decay Evaluation Logic

```python
class TrustDecayEvaluator:
    """Dynamically evaluate pattern trust based on operational signals"""
    
    # Thresholds
    PRESSURE_INCREASE_THRESHOLD = 0.05      # Upward trend in pressure
    VARIANCE_INCREASE_THRESHOLD = 0.02      # Upward trend in variance
    ROLLBACK_FREQUENCY_THRESHOLD = 0.05     # >5% rollbacks
    MIN_EFFECTIVE_SUCCESS_RATE = 0.90       # Minimum for auto-execute
    MINIMUM_DECAY_FACTOR = 0.70             # Don't decay below this
    
    # Decay multipliers (applied in sequence)
    PRESSURE_TREND_DECAY = 0.90              # Apply if pressure increasing
    VARIANCE_TREND_DECAY = 0.92              # Apply if variance increasing
    ROLLBACK_FREQ_DECAY = 0.85               # Apply if rollbacks frequent
    TIMEOUT_INCREASE_DECAY = 0.88            # Apply if timeout rate rising
    
    @staticmethod
    def evaluate_pattern(pattern: PatternRecord) -> None:
        """
        Re-evaluate pattern trust based on recent operational signals
        Updates pattern in-place
        """
        decay_factor = 1.0
        signals = []
        status = "TRUSTED"
        
        # 1. Pressure trend analysis
        recent_pressures = pattern.pressure_history[-20:]
        pressure_trend = TrustDecayEvaluator._calculate_trend(recent_pressures)
        pattern.pressure_trend = pressure_trend
        
        if pressure_trend > PRESSURE_INCREASE_THRESHOLD:
            decay_factor *= PRESSURE_TREND_DECAY
            signals.append("pressure_increasing")
            status = "WATCH"
        
        # 2. Variance trend analysis
        recent_variances = pattern.variance_history[-20:]
        variance_trend = TrustDecayEvaluator._calculate_trend(recent_variances)
        pattern.variance_trend = variance_trend
        
        if variance_trend > VARIANCE_INCREASE_THRESHOLD:
            decay_factor *= VARIANCE_TREND_DECAY
            signals.append("variance_increasing")
            status = "WATCH"
        
        # 3. Rollback frequency
        recent_rollbacks = len([r for r in pattern.rollback_history 
                                if r > datetime.now() - timedelta(days=1)])
        recent_total = len(pattern.recent_executions[-20:])
        
        rollback_freq = recent_rollbacks / max(recent_total, 1)
        pattern.rollback_frequency = rollback_freq
        
        if rollback_freq > ROLLBACK_FREQUENCY_THRESHOLD:
            decay_factor *= ROLLBACK_FREQ_DECAY
            signals.append("rollback_frequency_increasing")
            status = "REVIEW"
        
        # 4. Timeout rate trend
        recent_timeouts = sum(1 for e in pattern.recent_executions[-20:] 
                             if e.status == ExecutionStatus.FAILED)
        timeout_rate = recent_timeouts / max(len(pattern.recent_executions[-20:]), 1)
        baseline_timeout = pattern.timeout_baseline
        
        if timeout_rate > baseline_timeout * 1.5:  # 50% above baseline
            decay_factor *= TIMEOUT_INCREASE_DECAY
            signals.append("timeout_rate_increasing")
            status = "REVIEW"
        
        # Clamp decay factor
        decay_factor = max(decay_factor, MINIMUM_DECAY_FACTOR)
        pattern.trust_decay_factor = decay_factor
        
        # Calculate effective success rate
        pattern.effective_success_rate = pattern.success_rate * decay_factor
        
        # Determine final status and auto-execute capability
        if pattern.effective_success_rate < 0.90:
            status = "UNTRUST"
            pattern.can_auto_execute = False
            pattern.trusted = False
        elif pattern.effective_success_rate < 0.95:
            status = "REVIEW"
            pattern.can_auto_execute = False  # Require approval until recovered
        elif signals:
            status = "WATCH"
            pattern.can_auto_execute = True   # Still trusted, but watching
        else:
            status = "TRUSTED"
            pattern.can_auto_execute = True
        
        # Log status change
        if status != pattern.trust_status_history[-1]["status"]:
            pattern.trust_status_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "status": status,
                "reason": "; ".join(signals) if signals else "Normal operation",
                "decay_factor": decay_factor,
                "effective_rate": pattern.effective_success_rate
            })
        
        pattern.degradation_signals = signals
        pattern.last_trust_reevaluation = datetime.utcnow()
    
    @staticmethod
    def _calculate_trend(values: List[float]) -> float:
        """
        Calculate trend using linear regression on recent values
        Positive = increasing (degrading), Negative = decreasing (improving)
        """
        if len(values) < 2:
            return 0.0
        
        x = list(range(len(values)))
        y = values
        
        # Simple linear regression slope
        n = len(x)
        mean_x = sum(x) / n
        mean_y = sum(y) / n
        
        numerator = sum((x[i] - mean_x) * (y[i] - mean_y) for i in range(n))
        denominator = sum((x[i] - mean_x) ** 2 for i in range(n))
        
        if denominator == 0:
            return 0.0
        
        slope = numerator / denominator
        return slope
```

---

## Pressure History Monitoring

### Phase 6 Signals → Phase 7C Constraints

The Phase 6 operational signals (variance, timeout, recovery) directly drive Phase 7C decision-making:

```
Phase 6: Discovered Signals
  variance_score    (0.0 to 0.4+)
  timeout_rate      (0% to 40%+)
  recovery_latency  (seconds)
  
  ↓ Convert to ↓
  
Phase 7C: Operational Pressure
  pressure_score = 0.4 * (var/0.34) + 0.4 * (timeout/0.30) + 0.2 * (latency/40)
  
  ↓ Which determines ↓
  
Phase 7C: Execution Route
  if pressure < 0.40 and pattern trusted:
    → AUTO_EXECUTE
  elif pressure >= 0.40 or pattern watch:
    → REQUIRE_APPROVAL
  elif pressure >= 0.65 or critical region:
    → ESCALATE
```

### Pressure Monitoring Timeline

```python
class PressureHistoryMonitor:
    """Monitor pressure trends to detect early degradation"""
    
    def __init__(self, pattern_id: str):
        self.pattern_id = pattern_id
        self.pressure_readings: List[{
            "timestamp": datetime,
            "pressure_score": float,
            "variance": float,
            "timeout_rate": float,
            "recovery_latency": float,
            "region": str  # "A-C", "C-D", "D-E"
        }] = []
    
    def add_reading(self, execution_record: ExecutionRecord) -> None:
        """Record operational metrics from execution"""
        pressure = calculate_pressure_score(
            variance=execution_record.variance,
            timeout_rate=execution_record.timeout_rate,
            recovery_latency=execution_record.recovery_latency
        )
        
        self.pressure_readings.append({
            "timestamp": datetime.utcnow().isoformat(),
            "pressure_score": pressure,
            "variance": execution_record.variance,
            "timeout_rate": execution_record.timeout_rate,
            "recovery_latency": execution_record.recovery_latency,
            "region": classify_region(pressure)
        })
    
    def detect_trajectory(self) -> Dict[str, any]:
        """
        Detect pressure trajectory patterns
        Returns early warning if degradation path detected
        """
        if len(self.pressure_readings) < 5:
            return {"warning": None}
        
        recent = self.pressure_readings[-5:]
        pressures = [r["pressure_score"] for r in recent]
        
        # Calculate acceleration (second derivative)
        diffs = [pressures[i+1] - pressures[i] for i in range(len(pressures)-1)]
        acceleration = sum(diffs) / len(diffs)
        
        warnings = []
        
        # Ascending pressure = concerning
        if acceleration > 0.02:
            warnings.append({
                "type": "pressure_accelerating",
                "current": pressures[-1],
                "trend": "increasing",
                "rate": acceleration,
                "urgency": "medium"
            })
        
        # Region crossing imminent?
        if pressures[-1] > 0.35 and pressures[-1] < 0.45:  # Approaching C-D
            warnings.append({
                "type": "boundary_approaching",
                "boundary": "C-D",
                "distance": 0.55 - pressures[-1],
                "urgency": "high"
            })
        
        # Recovery latency increasing?
        recovery_latencies = [r["recovery_latency"] for r in recent]
        recovery_trend = sum([recovery_latencies[i+1] - recovery_latencies[i] 
                            for i in range(len(recovery_latencies)-1)]) / 3
        
        if recovery_trend > 2.0:  # Latency increasing
            warnings.append({
                "type": "recovery_latency_increasing",
                "trend": recovery_trend,
                "urgency": "medium"
            })
        
        return {
            "current_pressure": pressures[-1],
            "current_region": classify_region(pressures[-1]),
            "pressure_trend": acceleration,
            "warnings": warnings,
            "should_downgrade_trust": len(warnings) > 0
        }
```

### Integration with Trust Decay

```python
def reevaluate_pattern_with_pressure_history(
    pattern: PatternRecord,
    pressure_monitor: PressureHistoryMonitor
) -> None:
    """
    Combine trust decay with pressure trend analysis
    """
    # Standard trust decay evaluation
    TrustDecayEvaluator.evaluate_pattern(pattern)
    
    # Add pressure trajectory warning
    trajectory = pressure_monitor.detect_trajectory()
    
    # If trajectory shows degradation, downgrade trust more aggressively
    if trajectory["warnings"]:
        # Additional decay for early warning
        pattern.trust_decay_factor *= 0.95
        pattern.effective_success_rate = pattern.success_rate * pattern.trust_decay_factor
        
        # Log warnings
        pattern.degradation_signals.extend([
            w["type"] for w in trajectory["warnings"]
        ])
        
        # If approaching critical transition, escalate to review
        for warning in trajectory["warnings"]:
            if warning["urgency"] == "high":
                pattern.can_auto_execute = False
                break
```

---

## Advanced Operational Signals (Phase 7C Extensions)

### 1. Trust Recovery Dynamics

Not all degradation is permanent. Patterns that enter WATCH or REVIEW state should be able to recover if conditions stabilize.

```python
class TrustRecoveryEvaluator:
    """Enable gradual trust recovery from degraded states"""
    
    def evaluate_recovery(pattern: PatternRecord) -> bool:
        """
        Can this pattern recover from WATCH/REVIEW?
        Returns: True if recovery conditions met
        """
        
        # Requirement 1: Last 10 executions must be clean
        recent_10 = pattern.recent_executions[-10:]
        pressures = [e.pressure for e in recent_10]
        
        if not all(p < pattern.pressure_baseline * 1.2 for p in pressures):
            return False  # Still elevated
        
        # Requirement 2: No degradation signals in recent period
        if pattern.degradation_signals:
            return False  # Still degrading
        
        # Requirement 3: Pressure must be trending downward
        pressure_trend = calculate_trend(pressures)
        if pressure_trend > 0.0:
            return False  # Not improving
        
        return True  # Ready to recover
    
    @staticmethod
    def apply_recovery(pattern: PatternRecord) -> None:
        """
        Gradually restore trust from degraded state
        """
        
        if not TrustRecoveryEvaluator.evaluate_recovery(pattern):
            return  # Not ready
        
        # Gradual recovery: increase decay_factor slowly
        recovery_increment = 0.05  # 5% per recovery cycle
        new_decay = min(pattern.decay_factor + recovery_increment, 1.0)
        
        old_decay = pattern.decay_factor
        old_rate = pattern.effective_success_rate
        
        pattern.decay_factor = new_decay
        pattern.effective_success_rate = pattern.success_rate * new_decay
        
        # Log recovery
        pattern.trust_status_history.append({
            "timestamp": datetime.utcnow().isoformat(),
            "status": "RECOVERY_IN_PROGRESS",
            "reason": "Stable operation detected",
            "decay_factor_old": old_decay,
            "decay_factor_new": new_decay,
            "effective_rate_old": old_rate,
            "effective_rate_new": pattern.effective_success_rate
        })
        
        # When full recovery reached
        if pattern.decay_factor >= 0.99:
            pattern.decay_factor = 1.0
            pattern.trusted = True
            pattern.can_auto_execute = True
            pattern.trust_status_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "status": "TRUSTED",
                "reason": "Full recovery achieved",
                "decay_factor": 1.0
            })
```

**Key Insight:** Trust recovery is incremental, not binary. A pattern showing stable low-pressure execution can gradually restore auto-execute capability.

### 2. Cascading Failure Detection

Not all degradation signals are equal. When multiple signals appear in sequence, system is approaching cascade failure point and must escalate immediately.

```python
class CascadingFailureDetector:
    """
    Detect failure chains: variance ↑ → retry ↑ → timeout ↑ → rollback ↑
    
    Each stage is early warning for next stage
    Multiple stages = system saturation approaching
    """
    
    # Stage thresholds
    VARIANCE_SPIKE = 0.02          # Significant change per execution
    RETRY_FREQUENCY = 0.15         # >15% of executions retry
    TIMEOUT_RATE = 0.10            # >10% timeout rate
    ROLLBACK_CASCADE = 0.05         # >5% rollbacks = critical
    
    @staticmethod
    def detect_cascade(
        execution_history: List[ExecutionRecord],
        pattern_baselines: Dict
    ) -> Dict[str, any]:
        """
        Analyze recent execution history for cascade signatures
        """
        
        if len(execution_history) < 20:
            return {"cascade_stage": None, "risk": "insufficient_data"}
        
        recent = execution_history[-20:]
        signals = []
        cascade_stage = "HEALTHY"
        
        # Stage 1: Variance spike (early warning)
        variances = [e.variance for e in recent]
        variance_trend = calculate_trend(variances)
        if variance_trend > VARIANCE_SPIKE:
            signals.append("variance_increasing")
            cascade_stage = "STAGE_1_VARIANCE"
        
        # Stage 2: Retry frequency (system reacting)
        retries = sum(1 for e in recent if e.retry_count > 0)
        retry_rate = retries / 20
        if retry_rate > RETRY_FREQUENCY:
            signals.append("retry_frequency_up")
            cascade_stage = "STAGE_2_RETRY"
        
        # Stage 3: Timeout accumulation (saturation)
        timeouts = sum(1 for e in recent if e.timeout)
        timeout_rate = timeouts / 20
        baseline_timeout = pattern_baselines.get("timeout_rate", 0.05)
        if timeout_rate > baseline_timeout * 2:  # 2x baseline
            signals.append("timeout_rate_increasing")
            cascade_stage = "STAGE_3_TIMEOUT"
        
        # Stage 4: Rollback cascade (too late, must stop)
        rollbacks = sum(1 for e in recent if e.rollback_performed)
        rollback_rate = rollbacks / 20
        if rollback_rate > ROLLBACK_CASCADE:
            signals.append("rollback_cascade")
            cascade_stage = "STAGE_4_CRITICAL"
            
            return {
                "cascade_stage": cascade_stage,
                "risk": "critical",
                "signals": signals,
                "action": "ESCALATE_IMMEDIATELY",
                "reason": "Rollback cascade detected - system saturation imminent"
            }
        
        # Determine overall risk
        risk_level = {
            "HEALTHY": "low",
            "STAGE_1_VARIANCE": "medium",
            "STAGE_2_RETRY": "medium_high",
            "STAGE_3_TIMEOUT": "high",
            "STAGE_4_CRITICAL": "critical"
        }.get(cascade_stage, "unknown")
        
        return {
            "cascade_stage": cascade_stage,
            "risk": risk_level,
            "signals": signals,
            "action": "REQUIRE_APPROVAL" if risk_level in ["high", "critical"] else "WATCH",
            "recommendation": f"Pattern approaching {cascade_stage}"
        }
```

**Key Insight:** Cascading failure has identifiable stages. Each stage detection enables earlier intervention. Rollback cascade is the failure point - earlier stages are preventive opportunities.

### 3. Pressure Momentum (Acceleration Detection)

Pressure trending upward is concerning. But pressure *accelerating* upward is critical - system degradation is not just happening, it's accelerating.

```python
class PressureMomentumAnalyzer:
    """
    Analyze pressure trajectory using calculus:
    - Position: current pressure_score
    - Velocity: rate of change (first derivative)
    - Acceleration: rate of change of change (second derivative)
    
    High acceleration = rapid deterioration = high risk
    """
    
    @staticmethod
    def calculate_momentum(pressure_history: List[float]) -> Dict[str, any]:
        """
        Calculate pressure dynamics from recent history
        """
        
        if len(pressure_history) < 5:
            return {
                "status": "insufficient_data",
                "momentum": None
            }
        
        recent = pressure_history[-5:]  # Last 5 readings
        
        # First derivative: velocity (change per step)
        velocity = [recent[i+1] - recent[i] for i in range(len(recent)-1)]
        # [0.02, 0.03, 0.04, 0.05] = trending up
        
        # Second derivative: acceleration (change of change)
        acceleration = [velocity[i+1] - velocity[i] for i in range(len(velocity)-1)]
        # [0.01, 0.01, 0.01] = accelerating
        
        avg_velocity = sum(velocity) / len(velocity)
        avg_acceleration = sum(acceleration) / len(acceleration) if len(acceleration) > 0 else 0
        
        # Determine momentum status
        if avg_acceleration > 0.02:
            return {
                "status": "accelerating_upward",
                "position": recent[-1],
                "velocity": avg_velocity,
                "acceleration": avg_acceleration,
                "risk": "critical",
                "urgency": "immediate_escalation",
                "interpretation": f"Pressure {recent[-1]:.2f} rising at {avg_velocity:.3f}/step, accelerating at {avg_acceleration:.3f}"
            }
        
        elif avg_acceleration > 0.01:
            return {
                "status": "accelerating_upward",
                "position": recent[-1],
                "velocity": avg_velocity,
                "acceleration": avg_acceleration,
                "risk": "high",
                "urgency": "review_immediately",
                "interpretation": f"Pressure rising and accelerating - escalate before critical"
            }
        
        elif avg_acceleration > -0.005:
            return {
                "status": "gradually_increasing",
                "position": recent[-1],
                "velocity": avg_velocity,
                "acceleration": avg_acceleration,
                "risk": "medium",
                "urgency": "monitor_closely",
                "interpretation": f"Pressure rising slowly - watch for acceleration"
            }
        
        elif avg_acceleration < -0.01:
            return {
                "status": "improving",
                "position": recent[-1],
                "velocity": avg_velocity,
                "acceleration": avg_acceleration,
                "risk": "low",
                "urgency": "recovery_in_progress",
                "interpretation": f"Pressure declining and decelerating - recovery trajectory confirmed"
            }
        
        else:
            return {
                "status": "stable",
                "position": recent[-1],
                "velocity": avg_velocity,
                "acceleration": avg_acceleration,
                "risk": "low",
                "urgency": "none",
                "interpretation": "Pressure stable - continue monitoring"
            }
    
    @staticmethod
    def integrate_with_trust_decay(
        pattern: PatternRecord,
        momentum: Dict[str, any]
    ) -> None:
        """
        Apply momentum analysis to trust decay
        """
        
        if momentum["risk"] == "critical":
            # Apply emergency decay
            pattern.decay_factor *= 0.80  # Aggressive reduction
            pattern.can_auto_execute = False
            pattern.trust_status_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "status": "ESCALATE",
                "reason": f"Pressure momentum critical: {momentum['interpretation']}",
                "decay_factor": pattern.decay_factor,
                "momentum": momentum
            })
        
        elif momentum["risk"] == "high" and momentum["status"] == "accelerating_upward":
            # Apply additional decay beyond normal
            pattern.decay_factor *= 0.90  # Extra reduction
            pattern.can_auto_execute = False
            pattern.trust_status_history.append({
                "timestamp": datetime.utcnow().isoformat(),
                "status": "REVIEW",
                "reason": f"Pressure accelerating: {momentum['interpretation']}",
                "decay_factor": pattern.decay_factor
            })
```

**Key Insight:** Pressure *acceleration* (second derivative) is more predictive than pressure itself. A system with slowly rising pressure may stabilize. But accelerating pressure indicates system instability that will breach thresholds soon.

---

## Implementation Roadmap

### Phase 7C Checkpoint 1: Pattern Registry (Extended)
- [ ] Design base pattern registry schema
- [ ] Extend with dynamic trust fields (pressure baseline, trends, decay_factor)
- [ ] Add degradation signal tracking
- [ ] Implement pattern matching logic
- [ ] Create registry initialization from Phase 7B history
- [ ] Test pattern matching against Phase 7B execution records

### Phase 7C Checkpoint 2: Trust Decay System
- [ ] Implement TrustDecayEvaluator class
- [ ] Add pressure trend calculation (linear regression)
- [ ] Add variance trend calculation
- [ ] Add rollback frequency tracking
- [ ] Implement decay factor application logic
- [ ] Test decay logic with synthetic degradation scenarios
- [ ] Implement trust status history tracking

### Phase 7C Checkpoint 2b: Advanced Trust Management (NEW)
- [ ] Implement TrustRecoveryEvaluator
  - [ ] Stable period detection (last 10 clean executions)
  - [ ] Gradual decay_factor restoration (5% per cycle)
  - [ ] Recovery condition validation
  - [ ] Full recovery to TRUSTED state
- [ ] Implement CascadingFailureDetector
  - [ ] Stage 1: Variance spike detection
  - [ ] Stage 2: Retry frequency tracking
  - [ ] Stage 3: Timeout accumulation monitoring
  - [ ] Stage 4: Rollback cascade (critical) detection
  - [ ] Cascade routing (WATCH → REVIEW → ESCALATE)
- [ ] Implement PressureMomentumAnalyzer
  - [ ] First derivative (velocity) calculation
  - [ ] Second derivative (acceleration) calculation
  - [ ] Momentum-based risk assessment
  - [ ] Integration with trust decay system
  - [ ] Emergency escalation on critical acceleration
- [ ] Test all three systems with Phase 6 synthetic data

### Phase 7C Checkpoint 3: Pressure History Monitoring
- [ ] Implement PressureHistoryMonitor class
- [ ] Add Phase 6 signal → Phase 7C pressure conversion
- [ ] Implement trajectory detection
- [ ] Add early warning detection (boundary approaching, acceleration)
- [ ] Add recovery latency trend analysis
- [ ] Integrate with trust decay system
- [ ] Test with Phase 6 historical data

### Phase 7C Checkpoint 4: Execution Decision Logic (Enhanced)
- [ ] Update decision tree for effective_success_rate
- [ ] Add trust status routing (TRUSTED → auto, WATCH → review, REVIEW/UNTRUST → escalate)
- [ ] Add degradation signal consideration
- [ ] Add confidence threshold checking (0.70 minimum)
- [ ] Add region checking (safe A-C only for auto)
- [ ] Add constraint validation
- [ ] Test against simulated recommendations with degradation

### Phase 7C Checkpoint 5: Auto-Execution Implementation
- [ ] Implement auto-execute path for TRUSTED patterns
- [ ] Add real-time monitoring during execution
- [ ] Implement anomaly detection
- [ ] Add immediate rollback capability
- [ ] Add execution logging with degradation signal detection
- [ ] Test with Phase 7B patterns
- [ ] Test with simulated pressure increases

### Phase 7C Checkpoint 6: Feedback & Adaptation (Dynamic)
- [ ] Implement pattern statistics updating
- [ ] Implement trust decay reevaluation (every 5-10 executions)
- [ ] Add anomaly detection during execution
- [ ] Implement pattern downgrade logic (when decay_factor drops)
- [ ] Implement pattern upgrade logic (recovery from WATCH→TRUSTED)
- [ ] Test with simulated failure scenarios
- [ ] Test with recovery scenarios (pressure decreasing)
- [ ] Track and log all trust transitions

### Phase 7C Checkpoint 7: Validation & Rollout
- [ ] Comprehensive testing with Phase 7B data
- [ ] Safety property validation (constraints still enforced)
- [ ] Performance benchmarking
- [ ] Pressure trajectory validation against Phase 6 findings
- [ ] Test trust decay accuracy
- [ ] Documentation and user guide
- [ ] Production readiness assessment
- [ ] Monitoring dashboard (pressure trends, trust status)

---

## Phase 6 Findings → Phase 7C Implementation Mapping

### Critical Discoveries from Phase 6 Direct the Control Strategy

```
PHASE 6 FINDING                          PHASE 7C IMPLEMENTATION
──────────────────────────────────────────────────────────────────────────

Class A-C: Controllable                  Auto-execute allowed ONLY in A-C
Variance 0.0-0.147                       Use variance baseline to detect spikes
Timeout 0-11%                            Baseline timeout for anomaly detection

                                         ↓

Class D-E: Beyond control                Decomposition escalation path
Variance 0.33-0.34 (2.3x jump)          Monitor variance trend for D-E approach
Timeout 29-37% (2.7x jump)              Immediate approval if approaching

                                         ↓

C-D Boundary: Phase transition           Pressure score 0.55-0.75 = review zone
Sharp discontinuity (not gradual)        Can_auto_execute = false in boundary
Variance jump: 2.3x                      Early warning: pressure > baseline + 2σ
Timeout jump: 2.7x                       Trend detection: pressure_trend > 0.05

                                         ↓

Pressure Calibration:                    TrustDecayEvaluator uses these thresholds:
P ≈ 0.10 (Class A)                      decay_factor *= 0.90 if P increasing
P ≈ 0.25 (Class B)                      decay_factor *= 0.92 if variance increasing
P ≈ 0.55 (Class C)                      decay_factor *= 0.85 if rollbacks rising
P ≈ 0.75 (Class D) ← threshold           effective_rate = success_rate × decay
P ≈ 0.85 (Class E)                      Min effective_rate 0.90 for auto_execute

                                         ↓

Variance is early warning                PressureHistoryMonitor tracks:
Precedes timeout failures                - pressure_trend (slope)
Correlates with recovery latency         - variance_trend (acceleration)
                                         - Early warning at boundary approach
```

### Operational Pressure as the Unifying Signal

Phase 7C treats pressure score as the single unified signal integrating Phase 6 findings:

```python
# Phase 6 data points
variance_score: float        # 0.0 to 0.34+
timeout_rate: float          # 0% to 37%
recovery_latency: float      # 0s to 25s+

# Phase 6 thresholds
SAFE_VARIANCE_THRESHOLD = 0.15
SAFE_TIMEOUT_THRESHOLD = 0.12
CRITICAL_VARIANCE = 0.34
CRITICAL_TIMEOUT = 0.30

# Phase 7C unification
pressure_score = (
    0.4 * (variance_score / CRITICAL_VARIANCE) +
    0.4 * (timeout_rate / CRITICAL_TIMEOUT) +
    0.2 * (recovery_latency / 40)
)

# Maps directly to regions
if pressure_score < 0.40:
    region = "A-C"  # Safe: auto-execute allowed
elif pressure_score < 0.65:
    region = "C-D"  # Boundary: approval required
else:
    region = "D-E"  # Critical: escalation required
```

---

## Comparison: Phase 7B vs Phase 7C (Enhanced)

| Aspect | Phase 7B | Phase 7C |
|--------|----------|---------|
| **Recommendation** | Phase 7A-generated | Phase 7A-generated |
| **Known patterns** | All require approval | Trusted patterns auto-execute |
| **Novel patterns** | Require approval | Require approval |
| **Critical region** | Require approval | Always require approval |
| **Safe region (A-C)** | Require approval | Auto-execute if trusted |
| **Trust model** | Static (post-execution) | Dynamic (continuous evaluation) |
| **Trust states** | N/A | TRUSTED → WATCH → REVIEW → UNTRUST |
| **Trust recovery** | N/A | Gradual recovery if stabilized |
| **Degradation detection** | After failure | Before failure (early warning) |
| **Cascade detection** | N/A | Stage-by-stage (variance→retry→timeout→rollback) |
| **Momentum analysis** | N/A | Acceleration-based urgency (position, velocity, acceleration) |
| **Human involvement** | Always required | Required for novel/critical/degraded |
| **Execution speed** | Slower (manual) | Faster for stable trusted patterns |
| **Audit trail** | Complete | Complete + trust history |
| **Rollback** | Always available | Always available + recovery-aware |
| **Risk profile** | Lower | Higher (but continuously monitored) |
| **Operational overhead** | Higher | Lower for repeated stable patterns |
| **Adaptive capability** | Static routing | Dynamic routing + learning |
| **System maturity** | Governed execution | Operational immune system |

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
   - Success rate >90% in safe region (A-C)
   - Zero critical safety issues
   - Pressure history data for trend analysis

2. Pattern registry shows:
   - At least 3 patterns with >5 successful executions
   - At least 2 patterns with >95% success rate
   - Clear pattern emergence (not random)
   - Operational baselines established for pressure/variance/timeout
   - Stable pressure readings (std < mean × 0.10)

3. Pressure Monitoring Readiness:
   - Phase 6 calibration data applied to all patterns
   - Baseline pressure values calculated for each pattern
   - Variance/timeout/recovery baselines established
   - Trend detection logic tested on historical data
   - Early warning signals validated against Phase 6 findings

4. Trust Decay System Ready:
   - TrustDecayEvaluator implemented and tested
   - Decay thresholds calibrated (recommend: 0.90/0.92/0.85 multipliers)
   - Trust status transitions logged
   - Pattern downgrade logic tested
   - Pattern recovery logic ready

5. Advanced Operational Systems Ready (NEW):
   - TrustRecoveryEvaluator: Recovery from WATCH/REVIEW states
   - CascadingFailureDetector: Stage detection (variance→retry→timeout→rollback)
   - PressureMomentumAnalyzer: Acceleration-based urgency assessment
   - Integration testing between decay, recovery, cascade, and momentum systems
   - Tested with synthetic failure and recovery scenarios

6. Operational readiness:
   - Monitoring infrastructure ready (real-time + historical)
   - Rollback mechanisms tested
   - Admin notification system ready
   - Pressure trajectory alerts configured
   - Cascade stage alerts configured
   - Momentum acceleration alerts configured
   - Trust recovery monitoring in place
   - Documentation complete
   - Dashboard for:
     * Trust status and pressure trends
     * Cascade stages and recovery states
     * Momentum analysis (position, velocity, acceleration)
```

---

## Conclusion

Phase 7C represents a natural progression from observation-only (7A) → human-approved (7B) → semi-automatic (7C) control. By strictly limiting auto-execution to trusted patterns in the safe region, maintaining all audit and rollback capabilities, and preserving human oversight for novel or critical cases, Phase 7C can provide operational efficiency without compromising safety.

**Key Principle:** *Semi-automatic is not automatic. It is automatic-for-known-safe-patterns, with human oversight for everything else.*

---

**Status:** STRATEGY COMPLETE  
**Timeline:** Ready to proceed after Phase 7B reaches operational maturity (~100+ executions)  
**Safety:** All constraints designed; immutable; enforced in code
