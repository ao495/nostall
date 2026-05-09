# Gate Layer v01 Fixed

Fixed scope:
- resolve candidates into single_decision
- priority: hold > escalate > manual_review > allow
- invalid or missing candidates -> hold
- output decision_reason and source_candidates

Out of scope:
- auto fix
- external execution
- observer rewrite
- daemon control
- Resident Layer mutation
