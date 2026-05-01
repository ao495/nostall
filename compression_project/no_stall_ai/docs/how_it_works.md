# How NoStall Works

NoStall is a decision layer for CLI repair.

It does not just run a fix. It records why a fix was selected, whether it worked, and what happened next.

## Flow

```text
Error detected
  -> Observation: build context
  -> Decision: select strategy
  -> Execution: run steps
  -> Verification: compute score and confidence
  -> Fallback: try the next strategy when score is too low
  -> Report: write JSON and Markdown logs
```

## Context

For `missing_pytest`, NoStall currently observes:

- `venv_exists`
- `venv_broken_likely`
- `requirements_exists`
- `python_executable`
- `python_version`
- installed package count

## Strategy Selection

Strategies are selected by preconditions and priority.

Example:

```text
direct_install_strategy
  priority: 1
  precondition: venv exists and does not appear broken

requirements_install_strategy
  priority: 2
  precondition: requirements.txt exists

env_rebuild_strategy
  priority: 3
  precondition: requirements.txt exists and environment repair is needed
```

Fallback can still try later strategies when a previous strategy fails verification.

## Verification

Each attempt gets:

- `score`
- `confidence`
- `error_resolved`
- `command_completed`
- `blast_ok`

The default success threshold is `0.8`.

