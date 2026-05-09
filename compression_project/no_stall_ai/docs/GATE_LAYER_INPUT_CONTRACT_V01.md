# Gate Layer Input Contract v01

Purpose:
- Define what the Gate Layer receives from the Resident Layer.
- Keep the contract read-only.
- Gate decides, not observer.

Input shape:
```json
{
  "signals": {
    "confidence": "low",
    "stale_handoff": true,
    "recovered_from_log": false
  },
  "candidates": [
    "hold",
    "escalate"
  ]
}
```

Signals:
- confidence: low | med | high
- stale_handoff: true | false
- recovered_from_log: true | false

Candidates:
- allow
- hold
- escalate
- manual_review

Single decision:
- decision: allow | hold | escalate | manual_review
- reason: concise reason for the selected decision
- inputs_used: signals and candidates used to choose the decision

Contract rules:
- candidates are not decisions.
- single_decision is produced only by the Gate Layer.
- Resident Layer outputs signals and evidence only.
- Gate Layer may ignore invalid or missing signals and choose hold.

Non-goals:
- automatic decision execution
- automatic handoff rewrite
- checklist execution
- daemon control
- external connection
- local model call
