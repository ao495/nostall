# Phase 10 Classify Failure case_classify_005

- case_id: case_classify_005
- snapshot_signal_ok: true
- failure_class: confidence_too_low
- hot_error_class: environment_error
- prompt_decision: allow_dryrun
- codex_status: success
- codex_exit_code: 0
- snapshot_ref_missing_rate: 0.0
- unlock_status: locked
- unlock_reason: no_valid_low_risk_patch_candidate;candidate_invalidated_by_readonly_inspection
- patch_apply: disabled
- pass: true

Lesson:
Classify failure observations can expand decision distribution, but must not unlock patch apply.
