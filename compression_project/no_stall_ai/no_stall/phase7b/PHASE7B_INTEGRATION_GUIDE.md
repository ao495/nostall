# Phase 7B Integration Guide: Connecting Execution to Telemetry

## Overview

Phase 7B requires connecting NoStall's execution loop to telemetry recording. This guide shows the integration pattern WITHOUT modifying core Phase 7C logic.

## Integration Points

### 1. After Each Pattern Execution

```python
# In your main execution loop after pattern.execute()

from no_stall.phase7b import TelemetryRecorder
from datetime import datetime

recorder = TelemetryRecorder("phase7b_execution_log.jsonl")

# Generate execution_id
exec_id = f"exec_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{pattern.hash[:6]}"

# Record complete execution state
recorder.record_execution(
    execution_id=exec_id,
    
    task_info={
        "pattern_hash": pattern.hash,
        "task_class": pattern.task_class,
        "operation_name": pattern.operation_name,
    },
    
    recommendation={
        "recommendation": recommendation_type,  # "auto_execute", "enhanced_control", etc.
        "confidence": confidence_score,
    },
    
    approval={
        "approval": approval_decision,  # "approved", "denied"
        "approved_by": "system" or "human",
        "timestamp": approval_timestamp,
    },
    
    execution={
        "executed": True,
        "success": success_bool,
        "duration_seconds": duration,
    },
    
    rollback={
        "rollback_triggered": rollback_occurred,
        "reason": rollback_reason if rollback_occurred else None,
    },
    
    metrics={
        "pressure_score_before": pattern.pressure_history[-2] if len(pattern.pressure_history) > 1 else 0,
        "pressure_score_after": pattern.pressure_history[-1],
        "pressure_delta": pattern.pressure_history[-1] - (pattern.pressure_history[-2] if len(pattern.pressure_history) > 1 else 0),
        
        "variance_before": pattern.variance_history[-2] if len(pattern.variance_history) > 1 else 0,
        "variance_after": pattern.variance_history[-1],
        "variance_delta": pattern.variance_history[-1] - (pattern.variance_history[-2] if len(pattern.variance_history) > 1 else 0),
        
        "timeout": timeout_occurred,
        "timeout_count": pattern.timeout_count,
        
        "recovery_latency": recovery_latency_seconds,
        "rollback_count": pattern.rollback_count,
    },
    
    trust={
        "trust_status_before": pattern.trust_status_history[-2].value if len(pattern.trust_status_history) > 1 else "TRUSTED",
        "trust_status_after": pattern.trust_status.value,
        "decay_factor_before": pattern.decay_factor_history[-2] if len(pattern.decay_factor_history) > 1 else 1.0,
        "decay_factor_after": pattern.decay_factor,
        "degradation_signals": [s.name for s in pattern.degradation_signals],
    },
    
    cascade={
        "cascade_stage_before": pattern.cascade_stage_history[-2] if len(pattern.cascade_stage_history) > 1 else 0,
        "cascade_stage_after": pattern.cascade_stage,
    },
    
    recovery={
        "in_recovery_before": pattern.in_recovery_before,
        "in_recovery_after": pattern.in_recovery,
    },
)
```

### 2. Daily Summary Generation

```python
from no_stall.phase7b import TelemetryRecorder, DailyObservationMemo
from datetime import date

recorder = TelemetryRecorder("phase7b_execution_log.jsonl")
memo = DailyObservationMemo("no_stall/phase7b/daily_memos")

# At end of day
today = str(date.today())
executions = recorder.get_date_executions(today)

observations = [
    "✓ WATCH status increased (expected, normal)",
    "✓ Rollback occurred (good data point)",
    "⚠ Pressure acceleration detected (validates momentum)",
    "✓ Recovery successful (recovery dynamics working)",
]

questions = [
    "Is recovery speed optimal?",
    "Oscillation frequency baseline?",
]

signals_firing = {
    "pressure_increasing": count_signal(executions, "pressure_increasing"),
    "variance_increasing": count_signal(executions, "variance_increasing"),
    "recovery_latency_trend": count_signal(executions, "recovery_latency"),
}

memo.create_memo(
    date_str=today,
    execution_count=len(executions),
    observations=observations,
    questions=questions,
    signals_firing=signals_firing,
)
```

### 3. Weekly Summary Generation

```python
from no_stall.phase7b import TelemetryRecorder, WeeklyOperationalSummary
from datetime import date, timedelta

recorder = TelemetryRecorder("phase7b_execution_log.jsonl")
summary_gen = WeeklyOperationalSummary("no_stall/phase7b/weekly_summaries")

# At end of week
week_start = (date.today() - timedelta(days=6)).isoformat()
# Load all executions for the week
all_executions = recorder.load_all_executions()
week_executions = [
    e for e in all_executions
    if e["timestamp"].startswith(week_start.replace("-", "-"))
]

summary = summary_gen.compute_weekly_summary(week_start, week_executions)

# Add observations
summary["observations"] = [
    "Trust distribution is healthy",
    "No sustained oscillation observed",
    "Recovery rate exceeds 70% threshold",
]

summary_gen.save_summary(summary, week_start)
```

### 4. Operational Audit Updates

```python
from no_stall.phase7b import OperationalAuditTracker

audit = OperationalAuditTracker("no_stall/phase7b/audit")

# Initialize on first run
audit.init_audit_tables()

# Update signal inventory as you learn
audit.update_signal_inventory(
    signal_name="pressure_acceleration",
    evidence_level="Moderate",  # Updated from Promising
    notes="Implemented, Phase 7B validation showing correlation with degradation",
    action="Primary Phase 7B focus signal"
)

audit.update_signal_inventory(
    signal_name="semantic_drift",
    evidence_level="Weak",
    notes="Ruled out by Phase 5 research",
    action="Deactivate"
)

# Update failure pattern as you observe them
audit.update_failure_pattern(
    pattern_name="timeout_cascade",
    observed=True,
    phase6_data="Yes",
    detection_method="Timeout rate > 2x baseline",
    mitigation="Escalate to REVIEW"
)

audit.update_failure_pattern(
    pattern_name="false_recovery",
    observed=False,
    phase6_data="Not measured",
    detection_method="Re-degradation < 1 day",
    mitigation="Recovery condition checks"
)
```

## Key Integration Principles

### 1. Non-Intrusive Integration

- **No changes to core Phase 7C code**
- Telemetry recording happens AFTER pattern decisions
- Audit tracking is independent of execution logic

### 2. Complete State Capture

Every execution record must include:
- Pressure before/after (track distribution)
- Trust status before/after (track lifecycle)
- Cascade stage before/after (track progression)
- Recovery state (track effectiveness)
- Signals fired (track signal frequency)

### 3. Real Usage Only

- **Not synthetic benchmarks**
- Record actual Claude Code sessions, LLM integrations, real task routing
- Phase 7B learns from real degradation patterns, real recovery, real cascades

### 4. Lightweight Daily Observation

- 5 minutes per day
- Simple memo format (observations, questions, signals firing)
- No complex analysis, just tracking what happened

### 5. Weekly Aggregation

- 30 minutes per week
- Metrics computed from JSONL telemetry
- Track: pressure distribution, trust lifecycle, rollback frequency, recovery success rate

## Expected Data After 100 Executions

### Pressure Distribution Insight
```
Distribution shape visible
→ See if system stays in A-C or drifts toward D-E
→ Identify normal range vs outliers
```

### Trust Lifecycle Insight
```
How often TRUSTED → WATCH?
How often WATCH → REVIEW?
How often stays in REVIEW?
→ Understand decay frequency in operation
```

### Degradation Pattern Insight
```
Which sequences occur?
  a) TRUSTED → WATCH → REVIEW → UNTRUST
  b) TRUSTED → WATCH → recovery → TRUSTED
  c) TRUSTED → cascading → rollback
→ Validate which patterns actually happen
```

### False Recovery Detection
```
Pattern recovers → returns to TRUSTED
Then immediately degrades again
→ Measure false recovery rate (target: < 20%)
```

### Oscillation Frequency
```
Status flips per day per pattern
→ If > 2/day, oscillation problem exists
```

## File Structure

```
no_stall/phase7b/
├── __init__.py
├── telemetry_recorder_v01.py
├── PHASE7B_INTEGRATION_GUIDE.md (this file)
├── execution_log.jsonl (auto-created)
├── daily_memos/
│   ├── memo_2026-05-27.json
│   ├── memo_2026-05-28.json
│   └── ...
├── weekly_summaries/
│   ├── summary_2026-05-27.json (week starting 2026-05-27)
│   └── ...
└── audit/
    ├── implementation_assets.json
    ├── signal_inventory.json
    ├── failure_patterns.json
    ├── safety_boundaries.json
    └── open_questions.json
```

## Timeline

```
Daily:    Observation memo (5 min)
Weekly:   Operational summary (30 min)
Bi-weekly: Audit update (1 hour)

Total: ~2 hours/week for 2-3 weeks = ~100 executions

Target: Distribution understanding, not capability proof
```

## Success Criteria

✓ 100+ executions collected
✓ Diverse pattern types (A, B, C, maybe D)
✓ Real degradation occurred naturally
✓ Recovery was attempted
✓ Rollback happened at least once
✓ Oscillation patterns visible (if they exist)
✓ Pressure distribution shows shape
✓ At least 3 "near failure" cases documented
✓ Trust lifecycle visible
✓ Audit inventory complete
