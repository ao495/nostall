# Update Manager V01 Completion Memo

## Scope In (v01)
- Behavior-level update loop with minimal lifecycle:
  - `register_update`
  - `record_shadow_result`
  - `evaluate_shadow`
  - `apply_update`
  - `rollback_update`
  - `get_active`
- Promotion-gate style verdict output (`go` / `hold` / `candidate`) from shadow evidence.
- Single-file registry persistence via `registry_path` JSON.
- Layer-level active update tracking through `active_by_layer`.

## Scope Out (v01)
- JSONL audit log stream.
- CLI / daemon integration.
- Auto PR / GitHub workflow linkage.
- Dependency resolution across multiple layers.
- Historical analytics and automated policy evolution strategy.

## State Model (v01)
- Main states used in update rows:
  - `registered`
  - `shadowing`
  - `candidate`
  - `hold`
  - `go`
  - `active`
  - `rolled_back`
- Expected transitions:
  - `registered -> shadowing -> candidate|hold|go`
  - `go -> active`
  - `active -> rolled_back`

## Responsibility Boundaries
- `register_update`:
  - registers update metadata and initializes lifecycle fields.
- `record_shadow_result`:
  - appends shadow evidence only; does not evaluate promotion.
- `evaluate_shadow`:
  - computes verdict from thresholds and evidence only; does not apply.
- `apply_update`:
  - applies only pre-evaluated `go` update to active layer.
  - captures `rollback_target` from previous active update.
- `rollback_update`:
  - restores previous active update when possible, otherwise clears active for layer.
  - does not perform historical analysis.

## Persistence Boundary
- v01 includes:
  - registry JSON persistence (`save` / load on init).
  - state snapshot fields (`updates`, `active_by_layer`, `events`).
- v01 excludes:
  - append-only JSONL audit channel.
  - external storage backends.

## Completion Criteria (v01)
- minimal update lifecycle is executable end-to-end.
- shadow verdict and application are explicitly separated.
- rollback path works with and without a valid prior active target.
- boundary errors are deterministic for unknown update ids and invalid state operations.

## v02 Candidates
- JSONL audit event emission with stable schema.
- policy-promotion pipeline bridge (shared Go/Hold/Candidate semantics).
- explicit state-transition guard utility.
- richer per-layer safety policies (e.g., cooldown, rollback lockout, canary windows).
