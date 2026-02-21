from __future__ import annotations

from no_stall_ai.no_stall.codegen.multi_condition_fusion import compute_fusion_score


def test_compute_fusion_score_changes_with_history() -> None:
    history = [
        {"mode": "research_opt", "cause": "sigma_drop", "failure_type": "none"},
        {"mode": "research_opt", "cause": "sigma_drop", "failure_type": "none"},
        {"mode": "robust_opt", "cause": "law_reject", "failure_type": "constraint_violation"},
    ]
    reward_terms = {
        "reward_success": 0.6,
        "reward_failure": -0.4,
        "reward_drift": 0.3,
        "reward_violation": -0.2,
    }
    s1 = compute_fusion_score("research_opt", "sigma_drop", reward_terms, history)
    s2 = compute_fusion_score("robust_opt", "law_reject", reward_terms, history)
    assert -1.0 <= s1 <= 1.0
    assert -1.0 <= s2 <= 1.0
    assert s1 != s2


def test_compute_fusion_score_self_normalized() -> None:
    # Large reward magnitudes must still stay in a compact bounded range.
    score = compute_fusion_score(
        mode="research_opt",
        cause="sigma_drop",
        reward_terms={
            "reward_success": 100.0,
            "reward_failure": -100.0,
            "reward_drift": 100.0,
            "reward_violation": -100.0,
        },
        history_window=[{"mode": "research_opt", "cause": "sigma_drop", "failure_type": "none"}],
    )
    assert -1.0 < score < 1.0
