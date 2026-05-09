# Gate Layer Signal Mapping v01

Purpose:
- Map Resident Layer signals to Gate Layer decision candidates.
- Keep mappings as candidate signals only.
- Gate decides, not observer.

Signal mappings:
- confidence=low -> hold candidate
- stale_handoff=true -> escalate candidate
- recovered_from_log=true -> manual_review candidate
- confidence=high -> allow candidate

Signal sources:
- local_observer_v05 confidence
- resume_command_v07 stale_handoff
- mini_daemon_v02.1 recovered_from_log

Non-goals:
- automatic decision execution
- automatic handoff rewrite
- checklist execution
- daemon control
- external connection
- local model call
