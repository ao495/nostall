"""
Tests for Phase 5 Stage 4: Soft-Gate Adapter.

The adapter is a pure translation layer (no new judgment), so the decisive test
is #12: every converted output must pass the EXISTING soft_gate_v01 contract and
flow through SoftGateV01Builder. The rest pin the mapping + field generation.

  1. SOFT  -> WATCH
  2. HARD  -> GO
  3. OBSERVE -> HOLD
  4. REJECT  -> HOLD
  5. unknown promotion_type -> HOLD (fail-safe)
  6. rationale -> decision_rationale (non-empty string)
  7. required_actions -> next_actions (dict-shaped, non-empty)
  8. WATCH has reassessment_date and reassessment_criteria; GO has neither
  9. gate_results always has the 4 subkeys
 10. governance cap reflected in trust_confidence / non_interference (WATCH)
 11. high risk pushes pressure_profile to WATCH/HOLD
 12. converted output passes InputValidator AND SoftGateV01Builder
"""

import pytest

from no_stall.promotion.promotion_decision_v01 import PromotionDecision
from no_stall.promotion.soft_gate_adapter_v01 import (
    SoftGateAdapterV01,
    promotion_decision_to_decision_output,
    map_decision,
)
from no_stall.soft_gate.soft_gate_v01 import (
    InputValidator,
    InputContractError,
    SoftGateV01Builder,
)


def _decision(
    promotion_type: str,
    *,
    confidence=0.877,
    frequency=1.0,
    impact=0.865,
    governance=0.70,
    risk=0.10,
    final_score=0.775,
    cluster_id="cluster_00",
    theme="VALIDATION",
    rationale=None,
    required_actions=None,
) -> PromotionDecision:
    return PromotionDecision(
        decision_id=f"promotion_{cluster_id}",
        cluster_id=cluster_id,
        source_theme=theme,
        promotion_type=promotion_type,
        confidence=confidence,
        frequency=frequency,
        impact=impact,
        governance=governance,
        risk=risk,
        final_score=final_score,
        rationale=rationale or [f"{promotion_type} decision for {cluster_id}"],
        required_actions=required_actions or [
            "Route through soft_gate_v01 before hard enforcement",
            "Collect post-promotion outcome records",
            "Monitor retry/backoff latency side effects",
        ],
    )


# Canonical SOFT decision matching real cluster_00.
SOFT = _decision("SOFT")


def test_soft_maps_to_watch():
    out = promotion_decision_to_decision_output(SOFT)
    assert out["decision"] == "WATCH"
    assert map_decision("SOFT") == "WATCH"


def test_hard_maps_to_go():
    out = promotion_decision_to_decision_output(_decision("HARD", governance=0.85, risk=0.1))
    assert out["decision"] == "GO"


def test_observe_maps_to_hold():
    out = promotion_decision_to_decision_output(_decision("OBSERVE", confidence=0.6, final_score=0.5))
    assert out["decision"] == "HOLD"


def test_reject_maps_to_hold():
    out = promotion_decision_to_decision_output(_decision("REJECT", confidence=0.4, final_score=0.2))
    assert out["decision"] == "HOLD"


def test_unknown_promotion_type_is_failsafe_hold():
    out = promotion_decision_to_decision_output(_decision("SOMETHING_ELSE"))
    assert out["decision"] == "HOLD"
    assert map_decision("SOMETHING_ELSE") == "HOLD"


def test_rationale_becomes_decision_rationale():
    out = promotion_decision_to_decision_output(
        _decision("SOFT", rationale=["line one", "line two"])
    )
    assert isinstance(out["decision_rationale"], str)
    assert out["decision_rationale"].strip()
    assert "line one" in out["decision_rationale"]


def test_required_actions_become_next_actions():
    out = promotion_decision_to_decision_output(SOFT)
    assert len(out["next_actions"]) == len(SOFT.required_actions)
    assert all("description" in a for a in out["next_actions"])
    descriptions = [a["description"] for a in out["next_actions"]]
    assert "Collect post-promotion outcome records" in descriptions


def test_reassessment_fields_by_decision():
    watch = promotion_decision_to_decision_output(SOFT)
    assert watch["reassessment_date"] is not None
    assert watch["reassessment_criteria"] is not None

    go = promotion_decision_to_decision_output(_decision("HARD", governance=0.85))
    assert go["reassessment_date"] is None
    assert go["reassessment_criteria"] is None


def test_gate_results_has_four_subkeys():
    out = promotion_decision_to_decision_output(SOFT)
    assert set(out["gate_results"]) == {
        "evidence_freshness",
        "trust_confidence",
        "pressure_profile",
        "non_interference",
    }


def test_governance_cap_reflected_in_gates():
    out = promotion_decision_to_decision_output(SOFT)  # governance=0.70 (capped)
    gr = out["gate_results"]
    assert gr["evidence_freshness"] == "PASS"
    assert gr["trust_confidence"] == "WATCH"     # capped governance < 0.80
    assert gr["pressure_profile"] == "PASS"      # risk 0.10 low
    assert gr["non_interference"] == "WATCH"     # capped governance < 0.80


def test_high_risk_pushes_pressure_profile():
    watch = promotion_decision_to_decision_output(
        _decision("SOFT", risk=0.35)
    )
    assert watch["gate_results"]["pressure_profile"] == "WATCH"
    hold = promotion_decision_to_decision_output(
        _decision("OBSERVE", risk=0.6, confidence=0.6, final_score=0.5)
    )
    assert hold["gate_results"]["pressure_profile"] == "HOLD"


@pytest.mark.parametrize(
    "promotion_type,kwargs",
    [
        ("SOFT", {}),
        ("HARD", {"governance": 0.85, "risk": 0.1}),
        ("OBSERVE", {"confidence": 0.6, "final_score": 0.5}),
        ("REJECT", {"confidence": 0.4, "final_score": 0.2}),
        ("WEIRD", {}),
    ],
)
def test_output_passes_existing_soft_gate(promotion_type, kwargs, tmp_path):
    """The decisive guarantee: outputs flow through the real soft_gate."""
    out = promotion_decision_to_decision_output(_decision(promotion_type, **kwargs))

    # 1) Passes the input contract.
    InputValidator.validate(out)  # raises InputContractError on failure

    # 2) Flows through the full builder (transform + execute + audit).
    builder = SoftGateV01Builder(audit_dir=tmp_path)
    result = builder.build(out)
    assert result["success"] is True
    assert result["enforcement"] is False        # soft_gate is WARN-only


def test_adapter_convert_batch():
    decisions = [SOFT, _decision("OBSERVE", confidence=0.6, final_score=0.5)]
    outputs = SoftGateAdapterV01().convert(decisions)
    assert [o["decision"] for o in outputs] == ["WATCH", "HOLD"]
    for o in outputs:
        InputValidator.validate(o)
