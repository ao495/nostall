# Gate Replay Report v01 Fixed

Fixed scope:
- summarize gate_replay_v01 results
- output changed_count
- output decision_drift_rate
- output decision_delta
- output changed_rows
- render JSON and Markdown
- write report only when explicit output path is provided
- do not modify audit log

Out of scope:
- auto rule update
- audit mutation
- execution
- mutation
- daemon control
