# Gate Layer Decision Flow v01

Purpose:
- Define the minimum flow for turning Resident Layer signals into one Gate decision.
- Keep this as design only.
- Gate decides, not observer.

Flow:
1. collect signals
2. map candidates
3. resolve conflicts
4. output single decision

Candidate priority:
- hold > escalate > manual_review > allow

Decision output:
- decision: allow | hold | escalate | manual_review
- reason: concise explanation of the selected candidate
- inputs_used: list of Resident Layer signals used

Conflict notes:
- hold wins when confidence is low or required inputs are missing.
- escalate wins over manual_review when stale_handoff is blocking.
- manual_review wins over allow when recovery or mixed evidence is present.
- allow is only a candidate when confidence is high and no higher-priority candidate exists.

Non-goals:
- automatic decision execution
- automatic handoff rewrite
- checklist execution
- daemon control
- external connection
- local model call
