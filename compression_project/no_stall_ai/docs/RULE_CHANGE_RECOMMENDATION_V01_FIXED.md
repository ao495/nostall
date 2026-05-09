Fixed scope:
- accept rule_change_evaluator_v01 result
- accept gate_replay_report_v01 report
- output recommendation
- map safe to candidate_for_adoption
- map review to review_more
- map risky to reject_change
- map insufficient_data or unknown assessment to keep
- include recommendation_reason

Out of scope:
- rule update
- auto adoption
- audit mutation
- execution
- mutation
- daemon control
- observer rewrite
