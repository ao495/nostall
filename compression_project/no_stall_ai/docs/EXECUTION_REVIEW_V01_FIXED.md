# Execution Review v01 Fixed

Fixed scope:
- review execution_candidate before future execution
- output safe_to_execute and review_reason
- block when single_decision != allow
- block when execution_candidate is missing
- block when weighted_trace contains blocking signals
- no execution
- no mutation

Out of scope:
- actual execution
- auto fix
- daemon control
- observer rewrite
- handoff rewrite
