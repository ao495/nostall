"""
trust_signal_integration_v01.py
Phase 5.1 - Stage 8: Trust Signal Integration (OVERLAY layer).

Phase 5 Core (Stage 1-7) is FROZEN. Stage 8 does NOT change any frozen module's
behavior, responsibility boundary, public symbol, or report schema. It is a new,
external overlay layer that sits between Stage 7 (COLLECT) and Stage 5 (EVALUATE):

    Stage 7 OutcomeCollectorV01 -> PostPromotionOutcome[]
                                        |
              Stage 8 TrustSignalIntegrationV01 (this module)
              overlays phase7c degradation signals as tokens
                                        |
                                        v
    Stage 5 StabilityMonitorV01.evaluate(decision, enriched_outcomes)   <- unchanged

Why this needs no frozen-code edit
-----------------------------------
Stage 5 already derives ``self_destruction_risk`` by scanning each outcome's
non-benign ``signals`` for SELF_DESTRUCT_KEYWORDS (retry / latency / hold / degrad
/ destruct / loop / backoff), and its unlock gate requires self_destruction_risk
<= 0.15. So if Stage 8 injects phase7c degradation as signal tokens that Stage 5
*already* recognizes, the existing math does the rest: real trust decay naturally
raises self_destruction_risk and shuts the HARD governance gate. No Stage 5 edit.

Signal mapping (phase7c -> Stage 5-recognized token)
----------------------------------------------------
    recovery_latency_increasing   -> latency_regression   (via "latency")
    timeout_rate_increasing       -> retry_excess          (via "retry")
    rollback_frequency_increasing -> fallback_loop         (via "loop")
    pressure_increasing           -> degradation_pressure  (via "degrad")
    variance_increasing           -> degradation_variance  (via "degrad")

The first three are also Stage 7's REGRESSION_SIGNALS, so an enriched outcome that
is re-classified reads as a *regression* - consistent semantics across layers.

Responsibility boundary (strict): the verb is OVERLAY. Stage 8 makes NO stability
or lifecycle judgment - that stays in Stage 5/6. It only enriches the signal list.

Decoupling: this module does NOT import phase7c. It accepts any object exposing the
five degradation boolean attributes (a real ``DegradationSignals`` or a stub), so
it stays testable in isolation, exactly as Stage 5 is.

Run as a script:
    python no_stall/promotion/trust_signal_integration_v01.py \
        --outcomes path/to/outcomes.jsonl \
        --signals "pressure_increasing,timeout_rate_increasing" \
        --out reports/trust_signal_integration_v01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.stability_monitor_v01 import (
    PostPromotionOutcome,
    load_outcomes,
)


# ============================================================================
# 1. SIGNAL MAPPING (phase7c degradation attr -> Stage 5-recognized token)
# ============================================================================

# Order is deterministic so enrichment is reproducible.
SIGNAL_TOKEN_MAP: "dict[str, str]" = {
    "recovery_latency_increasing": "latency_regression",
    "timeout_rate_increasing": "retry_excess",
    "rollback_frequency_increasing": "fallback_loop",
    "pressure_increasing": "degradation_pressure",
    "variance_increasing": "degradation_variance",
}

# All five phase7c attributes, in mapping order.
DEGRADATION_ATTRS: "tuple[str, ...]" = tuple(SIGNAL_TOKEN_MAP.keys())


def active_tokens(degradation_signals: Any) -> List[str]:
    """Return the Stage 5 tokens for the degradation_signals that are active.

    Accepts any object exposing the five boolean degradation attributes
    (phase7c ``DegradationSignals`` or a duck-typed stub). Missing attributes
    are treated as inactive (False) so partial stubs are tolerated.
    """
    tokens: List[str] = []
    for attr, token in SIGNAL_TOKEN_MAP.items():
        if bool(getattr(degradation_signals, attr, False)):
            tokens.append(token)
    return tokens


# ============================================================================
# 2. OVERLAY
# ============================================================================


def _overlay_signals(existing: Sequence[str], tokens: Iterable[str]) -> List[str]:
    """Append degradation tokens to an outcome's signals, preserving order and
    avoiding duplicates (idempotent overlay)."""
    merged: List[str] = list(existing)
    seen = set(merged)
    for tok in tokens:
        if tok not in seen:
            seen.add(tok)
            merged.append(tok)
    return merged


class TrustSignalIntegrationV01:
    """Overlays phase7c trust-degradation signals onto Stage 7 outcomes.

    OVERLAY only - no stability or lifecycle judgment. The enriched outcomes are
    fed unchanged to ``StabilityMonitorV01.evaluate``.
    """

    def enrich(
        self,
        outcomes: Sequence[PostPromotionOutcome],
        degradation_signals: Any,
        *,
        decay_factor: Optional[float] = None,
    ) -> List[PostPromotionOutcome]:
        """Return outcomes with phase7c degradation tokens overlaid onto signals.

        - No active degradation signals -> outcomes returned unchanged (identity).
        - Otherwise each outcome gets the mapped tokens overlaid (deduped).
        - ``decay_factor`` is NOT written onto the frozen outcome; it is accepted
          for report passthrough only (see :func:`build_integration_report`).
        - Benign signals already on the outcome are preserved untouched.
        """
        tokens = active_tokens(degradation_signals)
        if not tokens:
            return list(outcomes)
        enriched: List[PostPromotionOutcome] = []
        for o in outcomes:
            enriched.append(replace(o, signals=_overlay_signals(o.signals, tokens)))
        return enriched


# ============================================================================
# 3. SERIALIZATION / CLI
# ============================================================================


class _SignalView:
    """Minimal DegradationSignals-like holder built from attribute names."""

    def __init__(self, active: Iterable[str]):
        active_set = set(active)
        for attr in DEGRADATION_ATTRS:
            setattr(self, attr, attr in active_set)


def integration_to_dict(
    original: Sequence[PostPromotionOutcome],
    enriched: Sequence[PostPromotionOutcome],
    tokens: Sequence[str],
    *,
    decay_factor: Optional[float] = None,
) -> Dict[str, Any]:
    return {
        "version": "trust_signal_integration_v01",
        "active_tokens": list(tokens),
        "decay_factor": decay_factor,
        "num_outcomes": len(enriched),
        "signals_added": sum(
            len(e.signals) - len(o.signals)
            for o, e in zip(original, enriched)
        ),
        "outcomes": [
            {
                "outcome_id": e.outcome_id,
                "decision_id": e.decision_id,
                "cluster_id": e.cluster_id,
                "result": e.result,
                "signals": e.signals,
            }
            for e in enriched
        ],
    }


def build_integration_report(
    outcomes_path: str | Path,
    active_signals: Sequence[str],
    *,
    decay_factor: Optional[float] = None,
) -> Dict[str, Any]:
    outcomes = load_outcomes(outcomes_path)
    signals = _SignalView(active_signals)
    tokens = active_tokens(signals)
    enriched = TrustSignalIntegrationV01().enrich(
        outcomes, signals, decay_factor=decay_factor
    )
    report = integration_to_dict(outcomes, enriched, tokens, decay_factor=decay_factor)
    report["outcomes_path"] = str(outcomes_path)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5.1 Stage 8: Trust Signal Integration (overlay)"
    )
    parser.add_argument(
        "--outcomes", required=True,
        help="JSONL of Stage 7 PostPromotionOutcome records (input)",
    )
    parser.add_argument(
        "--signals", default="",
        help=(
            "Comma-separated active phase7c degradation signals "
            f"(any of: {', '.join(DEGRADATION_ATTRS)})"
        ),
    )
    parser.add_argument("--decay-factor", type=float, default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    active = [s.strip() for s in args.signals.split(",") if s.strip()]
    unknown = [s for s in active if s not in SIGNAL_TOKEN_MAP]
    if unknown:
        parser.error(f"unknown degradation signal(s): {', '.join(unknown)}")

    report = build_integration_report(
        args.outcomes, active, decay_factor=args.decay_factor
    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"Enriched: {report['num_outcomes']} outcomes; "
        f"tokens={report['active_tokens']}; "
        f"signals_added={report['signals_added']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
