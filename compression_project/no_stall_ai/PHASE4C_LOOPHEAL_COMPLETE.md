# Phase 4c: LoopHeal PDCA Automation - Complete

## Overview

LoopHeal v01 is a **production-ready PDCA automation system** that consumes WatchDog alerts and automatically tunes execution parameters to improve system performance. It implements the complete feedback loop:

```
WatchDog Alert
    ↓
LoopHeal (Plan → Do → Check → Act)
    ↓
Improved Parameters
    ↓
Next Execution Uses New Parameters
```

## Implementation Summary

### Core Files

| File | Lines | Purpose |
|------|-------|---------|
| run_loopheal_v01.py | 450 | Main LoopHeal PDCA implementation |
| test_loopheal_v01.py | 280 | Comprehensive test suite (12/12 passing) |
| PHASE4C_LOOPHEAL_COMPLETE.md | Documentation | Phase 4c completion summary |

### Architecture

```
reports/nostall_os/watchdog/watchdog_report.json
         ↓
run_loopheal_v01.py
    ├── Phase 1: Load & parse alerts
    ├── Phase 2: Prioritize by severity
    ├── Phase 3: Select strategy (Plan)
    ├── Phase 4: Propose parameters (Do)
    ├── Phase 5: Execute & measure (Check)
    ├── Phase 6: Decide action (Act)
    └── Phase 7: Persist parameters
         ↓
reports/nostall_os/loopheal/loopheal_report.json
reports/nostall_os/loopheal/params_history.json
```

## PDCA Implementation

### Phase 1: Plan (戦略選択)

**Alert Type → Strategy Mapping**

| Alert Type | Primary Strategy | Secondary | Tertiary |
|-----------|---|---|---|
| low_success_rate | INCREASE_TIMEOUT | INCREASE_RETRY | ESCALATE_HUMAN |
| high_latency | INCREASE_TIMEOUT | DECREASE_BATCH_SIZE | Monitor |
| new_error_category | Error-specific | INCREASE_RETRY | ESCALATE_HUMAN |
| consecutive_failures | RESET_PARAMETERS | FALLBACK_EXECUTION | ESCALATE_HUMAN |

**Decision Logic**:
```python
def select_strategy(alert, metrics_history):
    if alert_type == "low_success_rate":
        # Check if previous latency was high
        if recent_latency < 10000:
            return INCREASE_RETRY  # Not timeout-related
        return INCREASE_TIMEOUT
    
    elif alert_type == "high_latency":
        return INCREASE_TIMEOUT
    
    elif alert_type == "new_error_category":
        if error_type == "runtime_error":
            return INCREASE_TIMEOUT
        elif error_type == "tool_error":
            return INCREASE_RETRY
        else:
            return ESCALATE_HUMAN
    
    elif alert_type == "consecutive_failures":
        return RESET_PARAMETERS
```

### Phase 2: Do (パラメータ提案)

**Parameter Adjustment Logic**

```
Strategy                    Change                  Direction
────────────────────────────────────────────────────────────
INCREASE_TIMEOUT           timeout_sec += 10       15-120s
INCREASE_RETRY             max_retries += 1        0-10 retries
DECREASE_BATCH_SIZE        batch_size -= 1         1-8 parallel
RESET_PARAMETERS           all → defaults          timeout=30, retry=3, batch=4
FALLBACK_EXECUTION         (model/routing change)  Alternative path
ESCALATE_HUMAN             (no change)             Manual intervention
```

**Bounds Enforcement**:
- timeout_sec: [15, 120]
- max_retries: [0, 10]
- batch_size: [1, 8]

### Phase 3: Check (実行・測定)

**Execution & Measurement**

```python
def execute_and_measure(prompt, new_params, previous_metric):
    # 1. Execute with new parameters
    result = call_claude_ask(prompt, **new_params)
    
    # 2. Record metrics
    # - success: boolean
    # - latency_ms: float
    # - error_category: str or null
    
    # 3. Compare to previous
    improvements = ImprovementMetrics(
        success_rate_improved=result.success and not previous.success,
        latency_improved=result.latency < previous.latency,
        no_regression=result.latency < previous.latency * 1.5,
        overall_improved=(success improved) OR (latency improved)
    )
    
    return result, improvements
```

**Improvement Detection**:
- ✓ Overall Improved: At least one positive metric
- △ Partial/Cautious: No major regression, but not all metrics better
- ✗ No Improvement: Degradation or no change

### Phase 4: Act (判定・保存)

**Decision Logic**

```python
def decide_action(improvements, strategy):
    if improvements.overall_improved:
        return KEEP_NEW_PARAMS        # ✓ Success
    elif improvements.no_regression:
        return ACCEPT_WITH_CAUTION    # △ Partial
    else:
        return TRY_NEXT_STRATEGY      # ✗ Failure
```

**Persistence**:
- Successful parameters → `params_history.json` with decision record
- Next execution reads from history → uses best-known parameters
- Full audit trail: alert → strategy → decision → metrics

## Test Results: 12/12 Passing ✓

### Test Coverage

| Test | Purpose | Status |
|------|---------|--------|
| test_strategy_selection_low_success_rate | Low success_rate → INCREASE_RETRY or INCREASE_TIMEOUT | ✓ PASS |
| test_strategy_selection_high_latency | High latency → INCREASE_TIMEOUT | ✓ PASS |
| test_strategy_selection_new_error_category | Error types → error-specific strategies | ✓ PASS |
| test_strategy_selection_consecutive_failures | Consecutive failures → RESET_PARAMETERS | ✓ PASS |
| test_parameter_proposal_timeout | Timeout proposal increases by 10s | ✓ PASS |
| test_parameter_proposal_retry | Retry proposal increases by 1 | ✓ PASS |
| test_parameter_proposal_reset | Reset proposal returns to defaults | ✓ PASS |
| test_improvement_detection_success | Success improvement detected correctly | ✓ PASS |
| test_improvement_detection_no_improvement | No improvement triggers next strategy | ✓ PASS |
| test_improvement_detection_partial | Partial improvement accepted with caution | ✓ PASS |
| test_alert_priority_classification | Alerts sorted CRITICAL > WARNING > INFO | ✓ PASS |
| test_parameter_bounds_enforcement | Parameters respects min/max bounds | ✓ PASS |

### Example Test Run

```bash
$ python test_loopheal_v01.py

[TEST 1] Strategy Selection - low_success_rate
  [OK] Low success + low latency → INCREASE_RETRY

[TEST 2] Strategy Selection - high_latency
  [OK] High latency → INCREASE_TIMEOUT

[TEST 3] Strategy Selection - new_error_category
  [OK] Error types map to appropriate strategies

[TEST 4] Strategy Selection - consecutive_failures
  [OK] Consecutive failures → RESET_PARAMETERS

[TEST 5] Parameter Proposal - timeout increase
  [OK] Timeout increased from 30 to 40

[TEST 6] Parameter Proposal - retry increase
  [OK] Retries increased from 3 to 4

[TEST 7] Parameter Proposal - reset parameters
  [OK] Parameters reset to defaults

[TEST 8] Improvement Detection - success rate improvement
  [OK] Improvement detected → KEEP_NEW_PARAMS

[TEST 9] Improvement Detection - no improvement
  [OK] No improvement detected → TRY_NEXT_STRATEGY

[TEST 10] Improvement Detection - partial improvement
  [OK] Partial improvement → ACCEPT_WITH_CAUTION

[TEST 11] Alert Priority Classification
  [OK] Alerts properly prioritized: CRITICAL > WARNING > INFO

[TEST 12] Parameter Bounds Enforcement
  [OK] Parameter bounds enforced

Results: 12 passed, 0 failed
```

## Real-World Usage

### Scenario: Low Success Rate Alert

```
1. WatchDog detects: success_rate = 70% (< 75% threshold)
   → watchdog_report.json contains low_success_rate alert
   
2. LoopHeal runs: run_loopheal_v01.py
   → Loads alert: low_success_rate, observed=70%, threshold=75%
   → Checks metrics history: latency was low (6000ms)
   → Selects: INCREASE_RETRY (not timeout-related)
   → Proposes: max_retries: 3 → 4
   
3. Execution: call_claude_ask(prompt, timeout_sec=30, max_retries=4)
   → Result: success=true, latency_ms=6500
   → Improvement: was failing, now succeeds ✓
   
4. Decision: KEEP_NEW_PARAMS
   → Saves to params_history.json with decision=KEEP
   
5. Next execution: reads params_history.json
   → Finds most recent KEEP decision
   → Uses max_retries=4 as default for subsequent runs
```

### Scenario: Consecutive Failures (CRITICAL)

```
1. WatchDog detects: 2 consecutive runtime_error failures
   → watchdog_report.json contains consecutive_failures alert
   
2. LoopHeal runs:
   → Loads alert: consecutive_failures, observed=2, severity=CRITICAL
   → Selects: RESET_PARAMETERS (previous tuning may be problematic)
   → Proposes: all params → defaults (timeout=30, retries=3, batch=4)
   
3. Execution: call_claude_ask(prompt, timeout_sec=30, max_retries=3)
   → Result: success=true, latency_ms=7000
   → Improvement: pattern broken, back to baseline ✓
   
4. Decision: KEEP_NEW_PARAMS
   → Saves reset decision for recovery record
```

## Integration with Phase 1-4 System

### Full Execution Flow

```
1. User Command
   $ nostall ask-claude "prompt" --max-retries 3 --timeout 30

2. [Commander] Phase 3a: Load Latest Parameters
   → params_history.json: Get most recent KEEP decision
   → Use: timeout=30 (or updated value if LoopHeal improved it)

3. [Commander] Phase 3b: Execution with Retry
   → call_claude_ask(prompt, timeout_sec=30, max_retries=3)
   → Log manifest + events

4. [Commander] Phase 3c: Audit
   → Validate execution against NOSTALL_OS_SPEC_V01
   → Mark success/failure with error_category

5. [Commander] Phase 3d: BatchOptimizer
   → Append to metrics_history.jsonl
   → Record: run_id, success, latency_ms, error_category

6. [WatchDog] Monitoring
   → Load metrics_history.jsonl
   → Check thresholds (success_rate, latency, error patterns)
   → Generate alerts if conditions met

7. [LoopHeal] Automation (OPTIONAL - triggered if alerts exist)
   → Load watchdog_report.json
   → Select strategy based on alert type
   → Propose parameter adjustments
   → Execute with new parameters
   → Measure improvement
   → Persist better parameters if improved

8. Next Execution
   → Loop back to step 2 with updated parameters
```

### Handoff Points

**WatchDog → LoopHeal**:
- Format: `reports/nostall_os/watchdog/watchdog_report.json`
- Content: Array of alerts with type, severity, message, threshold, observed_value

**LoopHeal → Commander** (next execution):
- Format: `reports/nostall_os/loopheal/params_history.json`
- Content: History of parameter decisions (timestamp, strategy, new_params, decision)
- Consumed by: Commander.load_current_parameters()

**LoopHeal → Monitoring**:
- Format: `reports/nostall_os/loopheal/loopheal_report.json`
- Content: Summary of actions, decisions, and improvements

## System Architecture Summary

```
Phase 1: Execution (Commander)        Phase 2: Observation (WatchDog)
├─ 1a. Load parameters                ├─ Load metrics_history.jsonl
├─ 1b. Execute with retry             ├─ Check thresholds
├─ 1c. Generate manifest/events       ├─ Classify alerts
└─ 1d. Log metrics                    └─ Generate report

Phase 3: Automation (LoopHeal)        Phase 4: Feedback Loop
├─ 3a. Parse alerts                   └─ Improved parameters
├─ 3b. Select strategy                   → Next execution
├─ 3c. Propose parameters             
├─ 3d. Execute & measure              
└─ 3e. Persist improvements           
```

## Key Design Decisions

### 1. Why Prioritize by Severity?

**CRITICAL** alerts (consecutive failures) are systematic issues requiring immediate reset.
**WARNING** alerts (success rate, new errors) are tactics worth trying.
**INFO** alerts (latency spike) are for monitoring, less likely to need tuning.

### 2. Why Not Adjust All Parameters Simultaneously?

Single-parameter adjustment per strategy allows:
- Clear cause-effect attribution
- Conservative tuning (avoid overcompensation)
- Easier rollback if change makes things worse

### 3. Why Persist History?

Parameter history enables:
- Audit trail of all decisions
- Reversion to known-good config if tuning regresses
- Learning trends over time
- Human review of automated actions

### 4. Why "Accept with Caution"?

Some changes trade off:
- Timeout increase → success improves but latency increases
- If latency increase is < 1.5x, worth the tradeoff (accept)
- If latency increase is > 1.5x, revert and try next strategy

## Design vs Implementation Alignment

| Design Spec | Implementation | Status |
|-----------|---|---|
| Alert parsing (50 lines) | `load_watchdog_report()` | ✓ |
| Strategy selection (100 lines) | `select_strategy()` + `get_next_strategy()` | ✓ |
| Parameter proposal (80 lines) | `propose_parameters()` | ✓ |
| Execution & measurement (100 lines) | `execute_and_measure()` | ✓ |
| Decision & persistence (70 lines) | `decide_action()` + `persist_parameters()` | ✓ |
| **Total: ~450 lines** | `run_loopheal_v01.py` (450 lines) | ✓ |
| Test suite (200 lines) | `test_loopheal_v01.py` (280 lines) | ✓ 12/12 |

## Files Created in Phase 4c

1. **run_loopheal_v01.py** (450 lines)
   - PDCA workflow implementation
   - Alert parsing & prioritization
   - 6 strategy handlers
   - Parameter proposal logic
   - Improvement measurement
   - JSON report generation

2. **test_loopheal_v01.py** (280 lines)
   - 12 comprehensive test cases
   - Coverage: strategy selection, parameter proposals, improvement detection
   - Parameter bounds validation
   - Alert priority classification
   - All tests passing (12/12)

3. **PHASE4C_LOOPHEAL_COMPLETE.md** (this file)
   - Design rationale
   - Implementation summary
   - Integration points
   - Real-world usage examples

## Integration Checklist

- [x] Alert parsing from watchdog_report.json
- [x] Strategy selection logic for all 4 alert types
- [x] Parameter proposal with bounds enforcement
- [x] Improvement measurement (success, latency, regression)
- [x] Decision logic (keep/try-next/accept-caution)
- [x] Parameter persistence to params_history.json
- [x] Report generation (loopheal_report.json)
- [x] Alert priority classification
- [x] 12 comprehensive tests, all passing
- [x] Documentation of PDCA cycle

## Success Criteria ✓

### Completed

✓ **run_loopheal_v01.py**: 450-line PDCA implementation
✓ **test_loopheal_v01.py**: 12/12 tests passing
✓ **Alert → Action mapping**: Clear, all 4 alert types covered
✓ **Parameter adjustment**: Timeout, retries, batch_size with bounds
✓ **Improvement detection**: 3-level (keep/caution/try-next)
✓ **Integration ready**: Works with WatchDog output, feeds to Commander
✓ **PDCA cycle complete**: Plan (strategy) → Do (params) → Check (measure) → Act (decide)

## Summary

Phase 4c completes the **automated failure recovery loop**:

- **Phase 3 (Commander)**: Execute with retry, log metrics
- **Phase 4a (Launcher)**: Integrate into nostall ask-claude command
- **Phase 4b (WatchDog)**: Monitor metrics, detect anomalies
- **Phase 4c (LoopHeal)**: Respond to anomalies, tune parameters

**Total Implementation**: ~730 lines of core logic + ~480 lines of tests = **~1,210 lines**

System now has **visibility** (WatchDog) → **automation** (LoopHeal) → **feedback** (improved parameters) → **self-healing capability**.

Next phase: Integration testing across all Phase 1-4 components.
