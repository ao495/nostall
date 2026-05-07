# PHASE10_3_CLASSIFY_FAILURE_DATASET_V01

## Summary

Phase 10.3 adds a reproducible classify-layer failure dataset.

The goal is to increase decision and error-class observations without forcing patch
candidates. This keeps Phase 10 in operation / observation mode.

## Dataset

```text
reports/phase10_classify_failure_dataset_v01.json
```

## Cases

```text
case_classify_001: ambiguous input
case_classify_002: weak error keyword
case_classify_003: import error text
case_classify_004: syntax error text
case_classify_005: environment/PATH mismatch text
```

## Fixed Rules

```text
mode: observation_only
unlock_effect: must_not_unlock
patch_apply: disabled
```

## Purpose

```text
Collect:
- decision_distribution
- error_class_distribution
- reproducible_rate
- classify failure stability
```

This dataset must not satisfy `valid_low_risk_patch_candidate` by itself.

## Next

Run the five classify cases one by one through the observation loop, then update:

```text
reports/phase10_unlock_report_v01.md
```

## Phase 10.3 Result

5 classification cases passed as control-observation baseline.

case_classify_005 was validated with --skip-codex due to Codex usage limit.
The classification, snapshot, unlock, and patch-disable paths passed.

Pending:
- Re-run case_classify_005 with Codex dryrun enabled after usage limit reset
- Confirm Codex diagnostic wording only

This does not block Phase 10.3 control-observation freeze.

## Status

- control_observation: fixed
- diagnostic_confirmation: pending
- reproducibility: ensured via dataset and logs (except codex diagnostic)
