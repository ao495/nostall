# State Definition

## Root
- `version`
- `xp_field`
- `laws`
- `rules`
- `constraints`
- `_accumulators` (internal)

## xp_field
- `cycle_stats`: total/success/drift/runtime/score aggregates
- `mode_usage`: per mode count
- `mini_success_rate`: per mini success stats
- `drift_events`: capped recent drift events
- `law_activation_stats`: per law hit count
- `reward_detail_mix`: mean of reward components

## laws
Map-wide law weights and enable flags.

## rules
Simple condition-action rules:
- `drift_gt`
- `cost_gt`
- `ambiguity_gt`
- `runtime_ms_gt`

## constraints
Execution bounds and safety gates:
- runtime/depth/cost/drift
- forbidden modes
- safety rules

