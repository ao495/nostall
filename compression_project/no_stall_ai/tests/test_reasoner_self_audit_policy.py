from no_stall.minis.reasoner_core.self_audit import build_retry_payload, generate_self_audit

import pytest


@pytest.fixture(autouse=True)
def _disable_learned_rules(monkeypatch):
    monkeypatch.setenv("NOSTALL_RULE_CANDIDATE_PATH", "__not_found_rule_candidate__.json")


def _base_payload() -> dict:
    return {
        "task": "policy select test",
        "constraints": {},
        "context": {},
        "meta": {"max_attempts": 1, "policy_mode": "auto"},
    }


def _result_with_scores(coherence: float, drift: float, stability: float, reward_gain: float) -> dict:
    return {
        "scores": {
            "coherence": coherence,
            "drift": drift,
            "stability": stability,
            "reward_gain": reward_gain,
        },
        "meta": {"policy_mode_selected": "structure-first"},
    }


def test_self_audit_policy_drift_high() -> None:
    audit = generate_self_audit(_base_payload(), _result_with_scores(0.8, 0.5, 0.8, 0.8))
    assert audit["recommended_policy"] == "structure-first"
    assert "drift_high" in audit["rule_hits"]


def test_self_audit_policy_reward_low() -> None:
    audit = generate_self_audit(_base_payload(), _result_with_scores(0.8, 0.1, 0.8, 0.2))
    assert audit["recommended_policy"] == "exploration"
    assert "reward_low" in audit["rule_hits"]


def test_self_audit_policy_stability_low() -> None:
    audit = generate_self_audit(_base_payload(), _result_with_scores(0.8, 0.1, 0.4, 0.9))
    assert audit["recommended_policy"] == "safety-first"
    assert "stability_low" in audit["rule_hits"]


def test_self_audit_policy_coherence_low() -> None:
    audit = generate_self_audit(_base_payload(), _result_with_scores(0.4, 0.1, 0.8, 0.9))
    assert audit["recommended_policy"] == "constraint-first"
    assert "coherence_low" in audit["rule_hits"]


def test_build_retry_payload_uses_recommended_policy() -> None:
    payload = _base_payload()
    audit = {"recommended_policy": "safety-first"}
    retry_payload = build_retry_payload(payload, audit)
    assert retry_payload["meta"]["policy_mode"] == "safety-first"
    assert retry_payload["meta"]["retry_reason"] == "self_audit_triggered"
