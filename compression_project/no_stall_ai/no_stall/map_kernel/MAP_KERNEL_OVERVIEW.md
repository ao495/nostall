# Map Kernel Overview

`Map Kernel` is the civilization core for NoStall.

## Responsibilities
- Aggregate cross-mini experience (`xp_field`)
- Enforce civilization-wide laws/rules/constraints
- Produce next-step recommendation for Mini/Runner
- Persist state/log/recommendation

## Files
- `map_kernel_state.json`
- `map_kernel_log.jsonl`
- `map_kernel_recommendation.json`

## Runtime Flow
1. `run_kernel_cycle(input_contract)` receives Mini/Runner output.
2. `process_input()` updates XP + evaluates rules/constraints.
3. Recommendation is written to `map_kernel_recommendation.json`.
4. Next cycle can consume `get_latest_recommendation()`.

