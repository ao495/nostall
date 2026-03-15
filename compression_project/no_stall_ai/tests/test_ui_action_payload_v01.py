from __future__ import annotations

from no_stall.research.ui_action_payload_v01 import (
    build_deepen_action_payload,
    build_rerun_action_payload,
    build_validate_action_payload,
)


def test_build_validate_action_payload_uses_leaf_and_law():
    chain = {
        "root_task_id": "task_001",
        "leaf_task_id": "task_003",
        "chain_task_ids": ["task_001", "task_002", "task_003"],
        "law_id": "law_007",
        "metric": "score",
        "total_metric_improvement": 0.14,
        "final_confidence": 0.71,
        "chain_score": 0.42,
    }
    payload = build_validate_action_payload(chain)
    assert payload["action_type"] == "validate"
    assert payload["target_chain"]["leaf_task_id"] == "task_003"
    assert payload["target_chain"]["law_id"] == "law_007"
    assert payload["enqueue_task"]["kind"] == "law_validation"
    assert payload["enqueue_task"]["research_phase"] == "validation"
    assert payload["enqueue_task"]["parent_task_id"] == "task_003"
    assert payload["enqueue_task"]["source"] == "top_chains_ui"


def test_build_validate_action_payload_falls_back_to_last_chain_task():
    chain = {
        "root_task_id": "task_root",
        "chain_task_ids": ["task_root", "task_mid", "task_leaf"],
        "total_metric_improvement": 0.0,
        "final_confidence": 0.0,
        "chain_score": 0.0,
    }
    payload = build_validate_action_payload(chain)
    assert payload["target_chain"]["leaf_task_id"] == "task_leaf"
    assert payload["enqueue_task"]["parent_task_id"] == "task_leaf"
    assert payload["enqueue_task"]["priority"] >= 0.1


def test_build_deepen_action_payload_uses_exploitation():
    chain = {
        "root_task_id": "task_100",
        "leaf_task_id": "task_103",
        "chain_task_ids": ["task_100", "task_103"],
        "task_kinds": ["mutation_variance_test", "diversity_expansion"],
        "total_metric_improvement": 0.2,
        "final_confidence": 0.6,
        "chain_score": 0.5,
    }
    payload = build_deepen_action_payload(chain)
    assert payload["action_type"] == "deepen"
    assert payload["enqueue_task"]["research_phase"] == "exploitation"
    assert payload["enqueue_task"]["kind"] == "diversity_expansion"
    assert payload["enqueue_task"]["params"]["trigger"] == "top_chains_deepen"


def test_build_rerun_action_payload_preserves_leaf_parent():
    chain = {
        "root_task_id": "task_a",
        "leaf_task_id": "task_c",
        "chain_task_ids": ["task_a", "task_b", "task_c"],
        "task_kinds": ["mutation_variance_test", "law_validation"],
        "chain_score": 0.4,
    }
    payload = build_rerun_action_payload(chain)
    assert payload["action_type"] == "rerun"
    assert payload["enqueue_task"]["parent_task_id"] == "task_c"
    assert payload["enqueue_task"]["kind"] == "law_validation"
    assert payload["enqueue_task"]["params"]["trigger"] == "top_chains_rerun"
