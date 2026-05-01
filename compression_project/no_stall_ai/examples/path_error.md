# Example: Path Error Resolution

## Scenario

A test command points at a missing file:

```powershell
python -m pytest tests/missing_test.py -q
```

## What NoStall Does

For `path_error`, NoStall uses the existing path assist logic:

1. Read the requested path.
2. Search common test roots.
3. Rank similar files.
4. Build a safe rerun command.

## Example Result

```json
{
  "recommended_path": "tests\\test_preflight_check_v01.py",
  "safe_rerun_command": "python -m pytest tests\\test_preflight_check_v01.py -q"
}
```

## Why This Matters

Path errors are often not code failures. They are execution context failures. NoStall separates that class from real test failures so the developer can retry with the right target.

