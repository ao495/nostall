# 3x2 Stability Control Protocol v1

## 1. Scope
This document defines the daily-use parallel control protocol for NoStall.
The objective is not model ranking, but attractor stability control under repeated loops.

## 2. Objective
Evaluate and improve the ability to keep quality around a stable attractor during long-running operation.

Primary question:
- How reliably can NoStall stay near the quality attractor while avoiding oscillation and re-divergence?

## 3. Stability Definition
System is considered stable when all conditions hold over the evaluation window:
1. `drift_after` remains in a low band.
2. Variance of `drift_after` remains below threshold.
3. Bias correction converges without persistent oscillation.
4. No re-divergence event after first convergence.

## 4. 3x2 Design Axes

### Axis A: Control Function (3)
1. `linear`
2. `exp`
3. `adaptive_k_sweep`

### Axis B: Temporal Horizon (2)
1. `short` (micro: 20-50 cycles)
2. `long` (macro: 100-200 cycles)

Total conditions: 6.

## 5. Conditions Matrix
| Condition ID | Function | Horizon | Purpose |
| --- | --- | --- | --- |
| C1 | linear | short | baseline local stability |
| C2 | linear | long | baseline long-run robustness |
| C3 | exp | short | fast convergence behavior |
| C4 | exp | long | oscillation/re-divergence risk |
| C5 | adaptive_k_sweep | short | local parameter sensitivity |
| C6 | adaptive_k_sweep | long | stability-speed tradeoff |

## 6. Metrics

### 6.1 Primary (Attractor Stability)
1. `mean_drift_after`
2. `var_drift_after`
3. `max_overshoot`
4. `re_divergence_count`
5. `distance_to_attractor_mean`
6. `distance_to_attractor_max`

### 6.2 Secondary (Convergence Dynamics)
1. `cycles_to_stabilization`
2. `oscillation_frequency`
3. `overshoot_recovery_cycles`
4. `alpha_decay_profile`

## 7. Attractor Distance
Define equilibrium drift as:
- `drift_equilibrium = median(drift_after in stable window)`

Then:
- `distance_to_attractor_t = abs(drift_after_t - drift_equilibrium)`

Use:
1. `mean(distance_to_attractor_t)`
2. `max(distance_to_attractor_t)`
3. slope of distance series (should be non-positive after convergence)

## 8. Protocol Steps
1. Reset runtime state for clean repeatability.
2. Run each condition with fixed seed and fixed prompt set.
3. Collect scheduler and loop outputs to artifacts.
4. Aggregate metrics by condition.
5. Compare by primary metrics first, secondary metrics second.
6. Select operating policy by attractor stability, not by short-term speed alone.

## 9. Decision Rules (v1)
1. Reject condition if `re_divergence_count > 0` in long horizon.
2. Reject condition if `var_drift_after` exceeds threshold.
3. Among survivors, choose minimum `distance_to_attractor_mean`.
4. Tie-break by minimum `cycles_to_stabilization`.

## 10. Output Artifacts
Required outputs per condition:
1. per-cycle scheduler output JSON
2. per-cycle loop output JSON
3. summary JSON
4. summary CSV
5. drift/distance time-series plots

## 11. Mapping to Existing Scripts
Current scripts can cover v1 with minimal changes:
1. `scripts/run_ab_exp_compare.py` -> C1 vs C3 (short)
2. `scripts/run_ab_long_exp.py` -> C2 vs C4 (long)
3. `scripts/run_k_exp_micro_sweep.py` -> C5 (short sensitivity)
4. `scripts/run_k_exp_sweep.py` -> C5/C6 extension
5. `scripts/aggregate_*.py` and `scripts/ts_analysis_ab_long.py` -> summary and diagnostics

Gap to close:
- Add `distance_to_attractor` computation in aggregators.

## 12. Risks and Controls
Risks:
1. runtime-generated files pollute git diff
2. non-determinism from environment drift
3. false wins from short horizon only

Controls:
1. keep runtime outputs under `artifacts/` only
2. pin env vars and seeds in run scripts
3. require long-horizon pass before policy promotion

## 13. Promotion Policy
Promote function/mode to daily default only if:
1. passes all long-horizon stability gates
2. improves `distance_to_attractor_mean` vs current default
3. does not increase `re_divergence_count`

## 14. Next Iteration (v2)
1. auto-select function by online stability signal
2. add mode switching policy (`daily`, `creative`, `high_precision`)
3. integrate attractor metrics into dashboard and scheduler guard
