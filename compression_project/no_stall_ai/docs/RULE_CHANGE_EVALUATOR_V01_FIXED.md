Fixed scope:
- evaluate replay_report from gate_replay_report_v01
- output safe_rule_change
- output drift_assessment
- mark decision_drift_rate < 0.05 as safe
- mark decision_drift_rate > 0.30 as risky
- require review for boundary and middle drift values
- block evaluation when replay rows are missing

Out of scope:
- auto rule update
- rule mutation
- audit mutation
- execution
- daemon control
- observer rewrite
