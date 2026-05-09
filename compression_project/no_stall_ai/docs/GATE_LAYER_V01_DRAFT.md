# Gate Layer v01 Draft

Purpose:
- Define the minimum decision vocabulary for future read-only integration.
- Keep Resident Layer outputs as inputs, not actions.
- Avoid auto rewrite, daemon control, external connection, or local model calls.

Decision states:
- allow: proceed because confidence is sufficient and no stale risk is blocking.
- hold: pause because confidence is low, evidence is stale, or required inputs are missing.
- escalate: surface the issue because the state is inconsistent or repeated recovery is needed.
- manual_review: ask a human to inspect when evidence is mixed or the next action changes state.

Read-only integration points:
- local_observer_v05 confidence
- resume_command_v07 stale_handoff and refresh_candidate
- mini_daemon_v02.1 recovered_from_log and recovery_entries_used

Non-goals:
- automatic handoff rewrite
- checklist execution
- daemon control
- external connection
- local model call
