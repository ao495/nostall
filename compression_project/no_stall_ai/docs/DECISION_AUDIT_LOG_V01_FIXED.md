# Decision Audit Log v01 Fixed

Fixed scope:
- append-only JSONL audit log
- record signals / candidates / single_decision / decision_reason
- record decision_trace / priority_trace / weighted_trace
- record execution_candidate
- do not record execution result or mutation

Out of scope:
- actual execution
- mutation logging
- auto fix
- daemon control
- observer rewrite
