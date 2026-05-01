# Decision Log

Every repair result can include a `decision_log`.

The goal is transparency: a developer should be able to see what NoStall believed, what it chose, and what actually happened.

## Shape

```json
{
  "error_type": "missing_pytest",
  "context_snapshot": {
    "venv_exists": true,
    "venv_broken_likely": false,
    "requirements_exists": true
  },
  "decision": {
    "selected_strategy": "direct_install_strategy",
    "priority": 1,
    "reason": {
      "venv_exists": true,
      "venv_broken_likely": false
    },
    "alternatives_available": []
  },
  "execution": {
    "strategy_name": "env_rebuild_strategy",
    "attempts": []
  },
  "verification": {
    "score": 1.0,
    "confidence": 1.0
  },
  "judgment": {
    "decision_correct": true,
    "alternative_would_succeed": "not_tested",
    "risk_assessment": "time (30sec), data loss (none)"
  }
}
```

## Fields

- `context_snapshot`: the observed environment facts used for strategy selection.
- `decision`: selected strategy, priority, and rejected alternatives.
- `execution`: commands and step results.
- `verification`: score and confidence after execution.
- `judgment`: whether the final selected/fallback result succeeded.

## Markdown Report

The CLI writes a human-readable report to:

```text
.nostall/logs/repair_<error_type>_<timestamp>.md
```

Use this when sharing a failure or reviewing why a repair was accepted.

