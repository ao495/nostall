# Gen-5 Quick Reference Guide

## The 4 Tasks at a Glance

### Task 1: Pattern Consistency Metric ✅
**File:** `nostall_parallel_runner.py` (lines 290-330)

```python
# BEFORE (Task 1):
"cycle_detected": bool(cycle)  # Just True/False

# AFTER (Task 1):
"pattern_consistency": 0.7,
"redundancy_gradient": -0.08,
"delta_trend": 0.18
```

**Logic:** Measures if API changes correlate with improvements
- 0.8: Strong positive (API ↑, delta ↑)
- 0.7: Elimination working (API ↓, delta ↑)
- 0.5: Structure improving only (API stable, delta ↑)
- 0.0: No pattern

---

### Task 2: 3-Cycle Pattern Detection ✅
**File:** `pattern_detector.py`

```python
PatternDetector()
├─ analyze_candidates(api_disappear_candidates)
└─ Returns: [
    {
        "pattern_id": "pat_0",
        "type": "api_eliminate_↓_+",
        "redundancy_gradient": -0.08,
        "confidence": 0.78
    }
]
```

**Algorithm:**
1. Sliding 3-cycle window
2. Calculate gradients
3. Assign confidence
4. Return pattern objects

---

### Task 3: Law Vectorization ✅
**File:** `law_engine.py`

```python
LawEngine()
├─ generate_laws(patterns) → Convert patterns to laws
├─ rank_laws(laws) → Sort by confidence
└─ Returns: [
    {
        "law_id": "law_a3f7d2c1",
        "name": "API Elimination Improves Structure",
        "conditions": {...},
        "effect": "When API usage decreases AND structure improves → API is safe to remove",
        "confidence": 0.78
    }
]
```

**Law Types Generated:**
- Type 1: API Elimination (redundancy ↓, delta ↑)
- Type 2: API Enhancement (redundancy ↑, delta ↑)
- Type 3: Structure-Only (redundancy stable, delta ↑)

---

### Task 4: Law Persistence ✅
**File:** `law_engine.py` method `persist_laws()`

```python
engine.persist_laws(laws, Path("nostall_os/state/law.json"))

# Output: law.json
{
    "discovered_laws": [
        {"law_id": "...", "name": "...", "confidence": 0.88},
        {"law_id": "...", "name": "...", "confidence": 0.78}
    ],
    "total_laws": 2,
    "last_updated": "2024-01-03T14:30:00"
}
```

**Features:**
- Incremental merge (no duplicates)
- Full metadata preservation
- Timestamp tracking
- Automatic initialization

---

## Integration Point

**Where It Happens:** Every observation cycle

```
_track_gen1_metrics()
├─ Flow metrics (Gen-4) ✅
├─ Structure metrics (Gen-4) ✅
├─ Dependency graph (Task 1) ✅
└─ Gen-5 Law Extraction (Tasks 2-4) ✅
    ├─ PatternDetector.analyze_candidates()
    ├─ LawEngine.generate_laws()
    ├─ LawEngine.rank_laws()
    └─ LawEngine.persist_laws()
```

**Auto-Execute:** No manual invocation needed. Happens automatically in every cycle.

---

## Test Results Summary

| Test | Result | Evidence |
|------|--------|----------|
| Pattern Consistency | ✅ PASS | 4/4 test cases |
| Pattern Detection | ✅ PASS | 5 candidates → 3 patterns |
| Law Generation | ✅ PASS | 3 patterns → 3 laws |
| Law Persistence | ✅ PASS | law.json created & verified |
| Integration | ✅ PASS | End-to-end pipeline working |

---

## State Extensions

**learning_state.json additions:**

```python
{
    "discovered_laws": [],           # Accumulates laws
    "api_disappear_candidates": [],  # Fed by mark_api_disappear_candidates()
    "redundancy_history": [],        # Last 12 values
    "dependency_graph_status": {
        "pattern_consistency": 0.7,
        "redundancy_gradient": -0.08,
        "delta_trend": 0.18
    }
}
```

---

## Code References

### PatternDetector Class
- `__init__(window_size=3)` - Initialize with sliding window
- `analyze_candidates(api_disappear_candidates)` - Detect patterns
- `get_top_patterns(count=3)` - Retrieve best patterns
- `_calculate_gradient()` - Helper: slope calculation
- `_calculate_confidence()` - Helper: score generation

### LawEngine Class
- `generate_laws(patterns)` - Convert patterns → laws
- `rank_laws(laws, by_metric)` - Sort by confidence/evidence
- `persist_laws(laws, output_path)` - Save to JSON
- `load_laws(input_path)` - Load existing laws
- `apply_law(law, current_state)` - Check applicability
- `_pattern_to_law()` - Helper: pattern transformation

---

## Execution Flow Example

```
Cycle 10:
  1. run_observation_cycle() → all 4 phases
  2. _track_gen1_metrics() processes answer
  3. Creates flow_snapshot + structure_snapshot
  4. Calculates delta_flow (0.28)
  5. Updates redundancy_history: [0.80, 0.75, 0.70]
  6. _update_dependency_graph() → pattern_consistency = 0.7
  7. mark_api_disappear_candidates() → 3 candidates in list
  8. _execute_gen5_law_extraction():
     a. detector.analyze_candidates() → 1 pattern
     b. engine.generate_laws() → 1 law
     c. engine.rank_laws() → sorted by confidence
     d. engine.persist_laws() → saved to law.json
  9. XP log entry written
  10. Cycle complete
```

---

## Expected Growth Pattern

**Cycles 1-3:** No law discovery (insufficient candidates)

**Cycles 4-5:** First patterns detected (minimum 3 candidates)

**Cycles 6-10:** 
- 3-5 patterns detected per cycle
- 1-2 laws generated per cycle
- law.json accumulates 5-10 laws

**Cycles 11+:**
- Law library reaches diversity
- Pattern types stabilize
- Ready for Gen-6 law application

---

## Key Equations

### Pattern Consistency (Task 1):
```
if redundancy_gradient > 0.05 AND delta_trend > 0.1:
    pattern_consistency = 0.8
elif redundancy_gradient < -0.05 AND delta_trend > 0.05:
    pattern_consistency = 0.7
elif |redundancy_gradient| < 0.05 AND delta_trend > 0.1:
    pattern_consistency = 0.5
else:
    pattern_consistency = 0.0
```

### Redundancy Gradient (Task 2):
```
redundancy_gradient = (last - first) / window_size
direction = "↑" if gradient > 0.05 else "↓" if gradient < -0.05 else "flat"
```

### Law Confidence (Task 3):
```
confidence = 0.4 * delta_consistency + 0.3 * delta_magnitude + 0.3 * redundancy_stability
```

---

## Troubleshooting

**Issue:** No patterns detected
- **Cause:** Need 3+ api_disappear_candidates
- **Fix:** Run more cycles (minimum 3-4)

**Issue:** Laws not persisting
- **Cause:** nostall_os/state/ directory missing
- **Fix:** Create directory manually or run metrics first

**Issue:** Low law confidence (<0.5)
- **Cause:** Inconsistent metric gradients
- **Fix:** Run more cycles for stable patterns

**Issue:** Duplicate laws in law.json
- **Cause:** (shouldn't happen - checked by law_id)
- **Fix:** Manually deduplicate or re-run persistence

---

## Next Steps: Gen-6 Preparation

Once law.json has 5+ laws:

```python
# Gen-6 pseudocode (not yet implemented)
for law in load_laws():
    if law_conditions_met(current_state, law):
        apply_recommendation(law['effect'])
        measure_improvement()
```

Gen-6 will enable **self-application of discovered laws**.

---

## Quick Start Checklist

- [x] pattern_detector.py created
- [x] law_engine.py created
- [x] nostall_parallel_runner.py integrated
- [x] Default state extended
- [x] Tests passing (4/4)
- [x] Ready for deployment

**Next:** Run observation cycles to populate law library.

---

*Gen-5 Quick Reference | 2024*
*For detailed documentation, see GEN5_PHASE_INITIALIZATION.md*
