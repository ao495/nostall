# Phase 5.1 / Stage 8 — Trust Signal Integration (DESIGN MEMO)

**Status:** IMPLEMENTED (2026-06-18) — `no_stall/promotion/trust_signal_integration_v01.py`
+ `tests/test_trust_signal_integration_v01.py` (16 tests pass; full promotion suite
88 pass, freeze intact). Verb realized as OVERLAY; no frozen-code edit. The decisive
test (degradation blocks `governance_unlocked` on otherwise clean/diverse/sufficient
outcomes) passes. Module is decoupled from phase7c (duck-typed degradation signals).
**Depends on:** Phase 5 Core (FROZEN, tag `knowledge-promotion-phase5-core`)
**Author note:** Design memo retained as-is below; implementation followed it faithfully.

---

## 1. Goal

Connect the existing `no_stall/phase7c_trust_evaluator_v01.py` degradation signals
into the Knowledge Promotion Layer so that *real trust decay* tightens promotion
stability — specifically feeding Stage 5's `self_destruction_risk`.

## 2. Hard constraint (the freeze)

Phase 5 Core Stage 1–7 is FROZEN. Stage 8 **must not**:
- edit any `*_v01.py` in `no_stall/promotion/` to change behavior,
- alter a frozen responsibility boundary, public symbol, or report schema.

Stage 8 is an **external integration layer**: a new module that *overlays* trust
degradation signals onto the `PostPromotionOutcome` stream produced by Stage 7,
then hands those enriched outcomes to Stage 5 unchanged.

```
Stage 7 OutcomeCollectorV01  →  PostPromotionOutcome[]
                                      │
                  Stage 8 TrustSignalIntegration (NEW)
                  overlays phase7c degradation signals
                                      │
                                      ▼
Stage 5 StabilityMonitorV01.evaluate(decision, enriched_outcomes)   ← unchanged
```

## 3. What phase7c provides (verified)

`TrustDecayEvaluator.evaluate_pattern(pattern) -> (decay_factor, DegradationSignals)`

Five degradation signals (each also applies a decay multiplier):

| phase7c signal | decay mult | meaning |
|----------------|-----------:|---------|
| `pressure_increasing` | 0.90 | load/pressure trending up |
| `variance_increasing` | 0.92 | output variance trending up |
| `rollback_frequency_increasing` | 0.85 | rollbacks > 5% |
| `timeout_rate_increasing` | 0.88 | timeouts > 1.5× baseline |
| `recovery_latency_increasing` | 0.87 | recovery latency trending up |

Plus `decay_factor ∈ [0.70, 1.0]`, `effective_success_rate = success_rate *
decay_factor`, and `can_auto_execute = effective_rate >= 0.90`.

## 4. The key insight — why no frozen change is needed

Stage 5 already computes `self_destruction_risk` from `outcome.signals` by scanning
for `SELF_DESTRUCT_KEYWORDS` (`retry, latency, hold, degrad, destruct, loop,
backoff`), and already excludes benign `monitor_*`/`watch_*` prefixes. And Stage 5's
unlock gate requires `self_destruction_risk <= 0.15`.

Therefore: if Stage 8 **injects phase7c degradation as signal tokens that Stage 5
already recognizes**, the existing math does the rest — degradation naturally
raises `self_destruction_risk`, which tightens STABLE classification and blocks
governance unlock. No Stage 5 edit. This is the clean seam.

## 5. Proposed signal mapping (phase7c → Stage 5-recognized tokens)

The mapping must produce tokens containing a `SELF_DESTRUCT_KEYWORD` (so Stage 5
counts them) and must NOT use a benign prefix.

| phase7c signal | injected token | recognized via |
|----------------|----------------|----------------|
| `recovery_latency_increasing` | `latency_regression` | `latency` |
| `timeout_rate_increasing` | `retry_excess` | `retry` |
| `rollback_frequency_increasing` | `fallback_loop` | `loop` |
| `pressure_increasing` | `degradation_pressure` | `degrad` |
| `variance_increasing` | `degradation_variance` | `degrad` |

Note: `latency_regression`/`retry_excess`/`fallback_loop` are also Stage 7's
REGRESSION_SIGNALS, so an enriched outcome carrying them will (correctly) read as a
*regression* if re-classified — consistent semantics across layers.

Open choice: inject per-outcome (overlay onto each PostPromotionOutcome) vs.
inject as a synthetic "trust-degradation outcome" appended to the stream. Per-
outcome overlay is closer to reality (the same execution both succeeded and showed
decay) and is the recommended default.

## 6. Proposed module

```
no_stall/promotion/trust_signal_integration_v01.py
tests/test_trust_signal_integration_v01.py
reports/trust_signal_integration_v01.json
```

Sketch (subject to refinement at implementation time):

```python
class TrustSignalIntegrationV01:
    def enrich(
        self,
        outcomes: list[PostPromotionOutcome],
        degradation_signals: DegradationSignals,   # from phase7c
        *,
        decay_factor: float | None = None,
    ) -> list[PostPromotionOutcome]:
        """Return outcomes with phase7c degradation tokens overlaid onto signals.
        Pure overlay; no stability/lifecycle judgment (that stays in Stage 5/6)."""
```

Responsibility verb: **OVERLAY** (between Stage 7 COLLECT and Stage 5 EVALUATE).
It must not judge stability or lifecycle.

## 7. Test plan sketch

1. no active degradation signals → outcomes unchanged
2. each phase7c signal maps to the documented Stage 5 token
3. benign signals on the outcome are preserved and still benign
4. enriched outcomes raise Stage 5 `self_destruction_risk` vs un-enriched
5. enough degradation → Stage 5 unlock blocked (`governance_unlocked=False`)
   even when outcomes are otherwise clean/diverse/sufficient
6. decay_factor passthrough recorded for reporting (no behavior change)
7. enriched outcomes still feed `StabilityMonitorV01.evaluate` with no glue
8. Stage 5 public behavior unchanged when Stage 8 is not used (freeze guard)

The decisive test (5) proves the integration's purpose: real trust decay can keep
the HARD governance gate shut.

## 8. Open questions for implementation

- Should `decay_factor` also be surfaced to Stage 6 lifecycle (e.g., a low decay
  factor caps lifecycle at WATCHING)? That would be a Stage 6 *consumer* change —
  acceptable only as a NEW field/path, not a frozen-logic edit. Defer unless needed.
- How are phase7c `PatternRecord`s associated with a promotion `cluster_id`? Likely
  via a mapping the caller supplies (same pattern as Stage 7's id resolution).
- Do we want a combined Stage 7+8 convenience runner, or keep them composable? Keep
  composable; a thin runner can come later.

## 9. One-line framing

> Stage 8 does not deepen the promotion logic — it lets NoStall's *existing* trust
> decay machinery speak into the frozen stability gate, so a pattern that is
> degrading in production cannot quietly earn HARD authority.
