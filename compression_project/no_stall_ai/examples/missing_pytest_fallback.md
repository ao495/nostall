# Example: Missing pytest with Fallback Recovery

## Scenario

- A virtual environment exists.
- `pytest` is not installed.
- `pip` is also missing from the environment.
- A fast direct install is selected first because the environment appears usable.
- Direct install fails.
- NoStall falls back until a strategy restores `pip` and installs dependencies.

## Command

```powershell
python -m no_stall.nl_cli.repair_cli_v01 repair missing_pytest `
  --error-output "ModuleNotFoundError: No module named 'pytest'"
```

## Output Shape

```text
Analyzing error...
Building context...
Strategy selection...
Execution...
  Attempt 1/3: direct_install_strategy failed
  Fallback triggered
  Attempt 2/3: requirements_install_strategy failed
  Fallback triggered
  Attempt 3/3: env_rebuild_strategy passed
Recovery successful via fallback
```

## What Happened

1. NoStall observed `missing_pytest`.
2. It selected `direct_install_strategy` because the venv existed and did not look broken.
3. The step failed because `python -m pip` was unavailable.
4. It attempted the next strategy, which also needed pip and failed.
5. It then used `env_rebuild_strategy`, restored pip via `ensurepip`, installed requirements, and verified `pytest`.

## Key Insight

The first decision was reasonable from the initial context. The value is that NoStall did not stop after that decision failed. It verified the result, saw `score < 0.8`, and continued to a stronger strategy.

