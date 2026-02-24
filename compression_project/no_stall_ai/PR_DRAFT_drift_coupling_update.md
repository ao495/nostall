# PR Draft: Default drift coupling → exponential (k=1.05)

Summary
-------
This PR updates the default `drift_coupling` configuration to use the exponential model with `k=1.05`.

Rationale
---------
A long A/B experiment (100 cycles) comparing `linear k=0.055` vs `exp k=1.05` demonstrates:
- ~40% reduction in `drift_after.mean` (0.0345 -> 0.0205)
- increase in `drift_delta.mean` (0.0974 -> 0.1114)
- stable rolling std and rapidly decaying ACF (no long-period oscillations)

Artifacts: `artifacts/ab_long_exp_k1_05/` (summary JSON, CSV, plots, ts analysis)

Changes
-------
- `config.yaml`: set `defaults.drift_coupling_mode: exp` and `defaults.drift_coupling_k: 1.05`
- `CHANGELOG.md`: add entry explaining experiment and rationale

Testing
-------
- Run `scripts/run_ab_long_exp.py` locally (100 cycles) and verify results in `artifacts/ab_long_exp_k1_05/`.
- Run `scripts/ts_analysis_ab_long.py` to produce timeseries/ACF/rolling-std plots.

Rollback
--------
To revert defaults, set `defaults.drift_coupling_mode: linear` and `defaults.drift_coupling_k: 0.055` in `config.yaml`.

Notes
-----
- This PR only changes defaults; runtime can still override via environment variables: `NO_STALL_DRIFT_COUPLING_MODE` and `NO_STALL_DRIFT_COUPLING_K`.
- Consider adding monitoring alerts (drift variance increase) after deployment.
