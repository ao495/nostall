# Execution Candidate v01 Fixed

Fixed scope:
- emit execution_candidate only when single_decision=allow
- return null for hold / escalate / manual_review
- include candidate type and reason
- no execution
- no mutation

Out of scope:
- actual execution
- auto fix
- daemon control
- observer rewrite
- handoff rewrite
