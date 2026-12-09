Fixed scope:
- accept rule_change_history_report_v01 output
- output trend_assessment
- classify insufficient_data when fewer than two drift points exist
- classify improving when drift decreases
- classify unstable when risky assessments increase with drift
- classify stabilizing when drift stays low and stable
- no adoption or mutation

Out of scope:
- auto adoption
- rule update
- history mutation
- audit mutation
- execution
- mutation
- daemon control
- observer rewrite
