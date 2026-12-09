# Resident Layer v2.0-pre Overview

What:
- Resident Layer: observe, restore, stale detection, confidence
- Mapper Layer: signals -> candidates
- Gate Layer: candidates -> single_decision with traces
- Execution Candidate Layer: suggest only
- Execution Review Layer: safe_to_execute and review_reason
- Audit Layer: append-only decision history

Flow:
1. observe
2. restore
3. explain
4. confidence
5. map
6. decide
7. weighted explain
8. suggest execution
9. review execution
10. audit

Guarantees:
- no actual execution
- no mutation
- append-only audit
- read-only observation
- explainable decisions

Current tag:
- resident-layer-v2.0-pre

Next candidates:
- execution_adapter_v01 (dryrun only)
- local_observer_v06 (signal aging and freshness weighting)
- decision audit viewer or report

Non-goals:
- actual execution
- auto fix
- daemon control
- observer rewrite
- handoff rewrite
- external connection
- local model call
