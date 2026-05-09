# Gate Replay v01 Fixed

Fixed scope:
- read append-only audit JSONL
- replay each row through current gate_pipeline_v03
- compare previous_decision and current_decision
- output changed_count and replayed rows
- no audit write
- no execution
- no mutation

Out of scope:
- changing audit log
- auto rule update
- execution
- mutation
- daemon control
