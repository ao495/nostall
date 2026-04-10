from __future__ import annotations

from pathlib import Path

import pytest

from no_stall.update_manager_v01 import ShadowThresholds, UpdateManagerV01


def test_shadow_evaluation_returns_candidate_when_sample_is_small(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="policy_update_001",
        layer="policy",
        artifact_path="configs/operational_policy_v02.json",
        candidate_version="v02",
        base_version="v01",
    )

    manager.record_shadow_result(
        update_id="policy_update_001",
        sample_id="sample_1",
        baseline_score=0.80,
        candidate_score=0.85,
    )

    verdict = manager.evaluate_shadow(update_id="policy_update_001")
    assert verdict["verdict"] == "candidate"
    assert "sample_count_below_threshold" in verdict["reason_codes"]


def test_shadow_go_apply_and_rollback_flow(tmp_path: Path) -> None:
    registry_path = tmp_path / "update_registry_v01.json"
    manager = UpdateManagerV01(registry_path)

    manager.register_update(
        update_id="policy_v1",
        layer="policy",
        artifact_path="configs/operational_policy_v01.json",
        candidate_version="v01",
        base_version="v00",
    )
    for index in range(5):
        manager.record_shadow_result(
            update_id="policy_v1",
            sample_id=f"base_{index}",
            baseline_score=0.70,
            candidate_score=0.80,
        )
    verdict_base = manager.evaluate_shadow(update_id="policy_v1")
    assert verdict_base["verdict"] == "go"
    manager.apply_update(update_id="policy_v1")

    manager.register_update(
        update_id="policy_v2",
        layer="policy",
        artifact_path="configs/operational_policy_v02.json",
        candidate_version="v02",
        base_version="v01",
    )
    for index in range(6):
        manager.record_shadow_result(
            update_id="policy_v2",
            sample_id=f"next_{index}",
            baseline_score=0.78,
            candidate_score=0.90,
        )
    verdict_next = manager.evaluate_shadow(
        update_id="policy_v2",
        thresholds=ShadowThresholds(min_samples=5, min_improvement_rate=0.7),
    )
    assert verdict_next["verdict"] == "go"

    manager.apply_update(update_id="policy_v2")
    active = manager.get_active("policy")
    assert active is not None
    assert active["update_id"] == "policy_v2"

    manager.rollback_update(update_id="policy_v2", reason="latency_regression_detected")
    rolled_back = manager.get_update("policy_v2")
    assert rolled_back is not None
    assert rolled_back["status"] == "rolled_back"
    assert rolled_back["rollback_reason"] == "latency_regression_detected"

    restored_active = manager.get_active("policy")
    assert restored_active is not None
    assert restored_active["update_id"] == "policy_v1"


def test_apply_requires_go_verdict(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="policy_update_hold",
        layer="policy",
        artifact_path="configs/operational_policy_hold.json",
        candidate_version="v_hold",
        base_version="v_base",
    )
    manager.record_shadow_result(
        update_id="policy_update_hold",
        sample_id="sample_hold",
        baseline_score=0.9,
        candidate_score=0.7,
        passed=False,
    )
    manager.evaluate_shadow(
        update_id="policy_update_hold",
        thresholds=ShadowThresholds(min_samples=1, min_improvement_rate=0.9),
    )

    with pytest.raises(ValueError):
        manager.apply_update(update_id="policy_update_hold")


def test_unknown_update_id_raises_key_error(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")

    with pytest.raises(KeyError):
        manager.record_shadow_result(
            update_id="missing_update",
            sample_id="sample_1",
            baseline_score=0.4,
            candidate_score=0.5,
        )
    with pytest.raises(KeyError):
        manager.evaluate_shadow(update_id="missing_update")
    with pytest.raises(KeyError):
        manager.apply_update(update_id="missing_update")
    with pytest.raises(KeyError):
        manager.rollback_update(update_id="missing_update", reason="not_found")

    assert manager.get_update("missing_update") is None
    assert manager.get_state()["updates"] == {}


def test_rollback_requires_active_status(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="policy_registered_only",
        layer="policy",
        artifact_path="configs/operational_policy_v10.json",
        candidate_version="v10",
        base_version="v09",
    )

    with pytest.raises(ValueError):
        manager.rollback_update(update_id="policy_registered_only", reason="invalid_state")


def test_apply_overwrites_active_and_sets_rollback_target(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")

    manager.register_update(
        update_id="policy_v1",
        layer="policy",
        artifact_path="configs/operational_policy_v01.json",
        candidate_version="v01",
        base_version="v00",
    )
    for index in range(5):
        manager.record_shadow_result(
            update_id="policy_v1",
            sample_id=f"v1_{index}",
            baseline_score=0.60,
            candidate_score=0.80,
        )
    manager.evaluate_shadow(update_id="policy_v1")
    manager.apply_update(update_id="policy_v1")

    manager.register_update(
        update_id="policy_v2",
        layer="policy",
        artifact_path="configs/operational_policy_v02.json",
        candidate_version="v02",
        base_version="v01",
    )
    for index in range(5):
        manager.record_shadow_result(
            update_id="policy_v2",
            sample_id=f"v2_{index}",
            baseline_score=0.70,
            candidate_score=0.90,
        )
    manager.evaluate_shadow(update_id="policy_v2")
    manager.apply_update(update_id="policy_v2")

    row = manager.get_update("policy_v2")
    assert row is not None
    assert row["status"] == "active"
    assert row["rollback_target"] is not None
    assert row["rollback_target"]["update_id"] == "policy_v1"


def test_evaluate_shadow_with_zero_samples_is_candidate(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="policy_no_samples",
        layer="policy",
        artifact_path="configs/operational_policy_empty.json",
        candidate_version="v_empty",
        base_version="v_base",
    )

    verdict = manager.evaluate_shadow(update_id="policy_no_samples")
    assert verdict["verdict"] == "candidate"
    assert verdict["sample_count"] == 0
    assert verdict["reason_codes"] == ["sample_count_below_threshold"]
