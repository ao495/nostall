# Knowledge Promotion Layer — Phase 5 Core Freeze

**Status:** FROZEN
**Frozen at:** 2026-06-11
**Scope:** Stage 1–7 (Knowledge Promotion Layer implementation)
**Tests:** 113 passed
**Machine-readable summary:** [reports/knowledge_promotion_phase5_core_summary.json](../reports/knowledge_promotion_phase5_core_summary.json)

---

## 1. What this freeze means

Phase 4 produced the *theory* of a Knowledge Promotion Layer (Promotion Strength ×
Stability, Patterns A/B/C/D on a 2-D plane). Phase 5 Core bridges that theory to
**runnable, tested code** inside NoStall.

The bridge is complete. This document freezes Stage 1–7 so that subsequent work
(phase7c trust integration, persistence, HARD-eligibility research) happens
*outside* the frozen core and cannot blur its boundary.

> "Frozen" = the responsibility boundaries, public symbols, and report schemas of
> Stage 1–7 are stable. Bug fixes are allowed; responsibility re-shuffles are not.
> New capability lands as a new stage in a new phase.

---

## 2. The pipeline (end to end)

```
experience_db.jsonl (raw evidence)
  │
  ▼ Stage 1  Evidence Convergence Detection      evidence_convergence_v01.py
  │            raw evidence → ConvergenceResult
  ▼ Stage 2  Pattern Network                     pattern_network_v01.py
  │            ConvergenceResult → PatternNetwork
  ▼ Stage 3  Promotion Decision                  promotion_decision_v01.py
  │            PatternNetwork → PromotionDecision (HARD/SOFT/OBSERVE/REJECT)
  ▼ Stage 4  Soft-Gate Adapter                   soft_gate_adapter_v01.py
  │            PromotionDecision → decision_output → soft_gate_v01 (existing)
  ▼ Stage 5  Stability Monitoring                stability_monitor_v01.py
  │            PromotionDecision + outcomes → StabilityAssessment (governance unlock)
  ▼ Stage 6  Promotion Loop Runner & Lifecycle   promotion_loop_runner_v01.py
  │            + StabilityAssessment → LifecycleResult (lifecycle_status)
  ▼ Stage 7  Real Outcome Collector              outcome_collector_v01.py
  │            soft_gate audit / experience_db → PostPromotionOutcome
  └──────────────── feeds back into Stage 5 (self-feeding loop) ──────────────┘
```

It is **not** a one-way pipeline. Stage 7 collects real operational outcomes that
Stage 5 consumes, so NoStall observes its own soft promotions and uses them to
decide future promotions.

---

## 3. Responsibility boundaries (the frozen contract)

| Stage | Verb | Input | Output | Must NOT do |
|------:|------|-------|--------|-------------|
| 1 | DETECT | raw evidence | ConvergenceResult | network/decision logic |
| 2 | STRUCTURE | ConvergenceResult | PatternNetwork | re-read raw db; promotion logic |
| 3 | DECIDE | PatternNetwork | PromotionDecision | translate to soft_gate schema |
| 4 | TRANSLATE | PromotionDecision | decision_output | make new promotion judgments |
| 5 | EVALUATE | decision + outcomes | StabilityAssessment | lifecycle/collection |
| 6 | UPDATE LIFECYCLE | decision + assessment | LifecycleResult | change Stage 3 thresholds/weights |
| 7 | COLLECT/NORMALIZE | operational logs | PostPromotionOutcome | stability/lifecycle judgment |

Each stage takes the previous stage's typed output (never the raw db again), which
is what keeps the boundaries clean and the tests deterministic.

---

## 4. Implementation files (frozen)

Package: `no_stall/promotion/` (3171 lines)

| File | Lines | Stage |
|------|------:|-------|
| `evidence_convergence_v01.py` | 375 | 1 |
| `pattern_network_v01.py` | 496 | 2 |
| `promotion_decision_v01.py` | 433 | 3 |
| `soft_gate_adapter_v01.py` | 362 | 4 |
| `stability_monitor_v01.py` | 576 | 5 |
| `promotion_loop_runner_v01.py` | 429 | 6 |
| `outcome_collector_v01.py` | 391 | 7 |
| `__init__.py` (public exports) | 109 | — |

Tests: `tests/test_*_v01.py` (1486 lines) + existing `tests/test_soft_gate_v01.py`.

Generated reports: `reports/{evidence_convergence,pattern_network,promotion_decision,
soft_gate_adapter,stability_monitor,promotion_loop_runner,outcome_collector}_v01.json`.

---

## 5. cluster_00 — the worked example (real data)

The whole pipeline was validated on one real cluster discovered in
`experience_db.jsonl`:

```
Stage 1  JSON_Schema_Error_Handling=0.928, Config_Recovery=0.702, Retry_Backoff=0.643
         (Encoding, Outcome_Join excluded: independence=1)
Stage 2  cluster_00 (strength 0.877): JSON --precedes--> Config --precedes--> Retry
         dominant theme VALIDATION; RULE_CANDIDATE
Stage 3  SOFT  (final 0.775; governance 0.70 capped; impact 0.865)
Stage 4  WATCH (gate_results ef=PASS tc=WATCH pp=PASS ni=WATCH; enforcement=False)
Stage 5  t0: INSUFFICIENT (locked)   t1 (12 clean diverse): STABLE, gov 0.70→0.85
Stage 6  t0: CANDIDATE               t1: STABLE_SOFT (policy cannot force HARD)
Stage 7  real audit jsonl → success outcomes → Stage 5 (loop self-feeds)
```

cluster_00's settled lifecycle is **STABLE_SOFT**: trustworthy for
warn/recommendation/preflight, never auto-enforced.

---

## 6. Design decisions captured at freeze

### 6.1 History ≠ Learning (Stage 1)
Convergence requires `independence >= 2` (multiple *distinct* observations), so
ten identical log lines (caching) never promote; only independent corroboration
(learning) does. This is the core Phase-4 thesis realized in code.

### 6.2 Two structural HARD safeguards (Stage 3)
- **Governance ceiling 0.70**: governance cannot exceed 0.70 until real
  post-promotion stability is observed (Stage 5's job). HARD needs ≥0.80, so
  nothing is HARD on first evaluation.
- **Impact is structural**: impact = pipeline coverage + edge quality, so a lone
  strong pattern cannot reach HARD's impact floor — only a real
  validation→recovery→fault-tolerance *structure* can.

### 6.3 The HARD double-lock & SOFT-STABLE (Stage 3 + 6)
HARD is double-locked: `governance ≥ 0.80` **and** `final_score ≥ 0.85`.
cluster_00's final_score structurally tops out near **0.805**, so even fully
observed it never reaches HARD under v0.1 weights.

**Decision:** this is *correct conservative behavior, not a bug.* Thresholds and
weights are NOT changed. Instead Stage 6 adds a `lifecycle_status` layer and
splits HARD into:
- `HARD_ELIGIBLE` — reachable automatically (final ≥ 0.80, gov unlocked, risk ≤ 0.15, regression 0)
- `HARD_APPROVED` — `HARD_ELIGIBLE` **+** explicit policy **+** manual review (both default off)

Three-tier principle:
```
strong                         → SOFT
doesn't break (observed)       → SOFT-STABLE
authority-change justified     → HARD (ELIGIBLE → APPROVED)
```

### 6.4 Governance unlock is the loop's keyhole (Stage 5)
The 0.70 ceiling is lifted *only* by observing stability (≥10 clean outcomes,
zero regression, low self-destruction). Negative deltas (DEGRADED) still apply
while the ceiling stays closed, so trust can drop without unlocking.

### 6.5 Integration bug fixed at freeze: benign vs degradation signals (Stage 5/7)
Stage 7 emits `monitor_retry_backoff_latency` (a *watch* signal). Stage 5's
keyword scan (retry/latency/backoff) initially misread it as self-destruction and
flipped clean outcomes to DEGRADED. Fixed via `BENIGN_SIGNAL_PREFIXES`
(`monitor_`, `watch_`, `soft_gate_`, `non_interference`) excluded from latency and
self-destruction detection. **Lesson:** crossing layers requires distinguishing
*monitoring-intent* signals from *observed-degradation* signals.

---

## 7. Test ledger (113 passed)

| Suite | Tests |
|-------|------:|
| Stage 1 evidence convergence | 8 |
| Stage 2 pattern network | 11 |
| Stage 3 promotion decision | 13 |
| Stage 4 soft-gate adapter | 17 |
| Stage 5 stability monitor | 15 |
| Stage 6 promotion loop runner | 13 |
| Stage 7 outcome collector | 15 |
| existing soft_gate_v01 | 21 |
| **Total** | **113** |

Decisive integration guarantees pinned by tests:
- Stage 4 output passes the *existing* `InputValidator` + `SoftGateV01Builder`.
- Stage 7 output feeds `StabilityMonitorV01` with no glue.
- Stage 6 asserts Stage 3 constants are unchanged (`HARD_MIN_FINAL==0.85`, etc.).

---

## 8. NOT frozen — next phase candidates

These are explicitly **outside** Phase 5 Core. They extend, but must not alter,
the frozen Stage 1–7 boundaries.

- **Phase 5.1 / Phase 6 — Stage 8: phase7c Trust Signal Integration.**
  Connect `phase7c_trust_evaluator_v01` (Decay Factor, 5 Degradation Signals) into
  Stage 5's `self_destruction_risk` input. Now meaningful because Stage 7 supplies
  real outcomes.
- **Stage 9: Lifecycle persistence.** Record per-cluster `lifecycle_status` history
  and track transitions over time.
- **Research: HARD_ELIGIBLE reach path.** What additional evidence
  (confidence/impact/frequency) would push cluster_00's final ≥ 0.80, and should
  the weights be revisited once a second cluster appears.

---

## 9. One-line statement

> Phase 5 Core takes the Knowledge Promotion Layer from a Phase-4 *idea* to a
> running, tested, self-feeding loop in NoStall — where a strong pattern becomes a
> SOFT recommendation, earns SOFT-STABLE only by being observed not to break, and
> can never auto-acquire HARD enforcement authority.
