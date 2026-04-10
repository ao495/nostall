from __future__ import annotations

import json
from pathlib import Path

import pytest

from no_stall.update_manager_v01 import ShadowThresholds, UpdateManagerV01
from no_stall.update_observation_memo_v01 import (
    build_update_observation_memo,
    write_update_observation_memo,
)


def test_build_memo_with_last_evaluation(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="update_eval",
        layer="policy",
        artifact_path="configs/operational_policy_v10.json",
        candidate_version="v10",
        base_version="v09",
    )
    manager.record_shadow_result(
        update_id="update_eval",
        sample_id="s1",
        baseline_score=0.6,
        candidate_score=0.9,
    )
    manager.evaluate_shadow(update_id="update_eval", thresholds=ShadowThresholds(min_samples=1))

    memo = build_update_observation_memo(manager=manager, update_id="update_eval")
    assert memo["decision"] in {"go", "hold", "candidate"}
    assert isinstance(memo["reason_codes"], list)
    assert memo["evidence"]["sample_count"] == 1


def test_build_memo_without_last_evaluation_uses_not_evaluated(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="update_not_eval",
        layer="policy",
        artifact_path="configs/operational_policy_v11.json",
        candidate_version="v11",
        base_version="v10",
    )
    manager.record_shadow_result(
        update_id="update_not_eval",
        sample_id="s1",
        baseline_score=0.7,
        candidate_score=0.8,
    )

    memo = build_update_observation_memo(manager=manager, update_id="update_not_eval")
    assert memo["decision"] == "not_evaluated"
    assert memo["reason_codes"] == ["not_evaluated"]
    assert memo["evidence"]["sample_count"] == 1


def test_build_memo_with_zero_shadow_results_keeps_evidence_shape(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="update_zero",
        layer="policy",
        artifact_path="configs/operational_policy_v12.json",
        candidate_version="v12",
        base_version="v11",
    )

    memo = build_update_observation_memo(manager=manager, update_id="update_zero")
    assert memo["decision"] == "not_evaluated"
    assert memo["reason_codes"] == ["not_evaluated", "no_shadow_results"]
    assert memo["evidence"] == {
        "sample_count": 0,
        "improvement_rate": 0.0,
        "regression_rate": 0.0,
        "mean_delta": 0.0,
    }


def test_write_memo_saves_json_to_expected_path(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")
    manager.register_update(
        update_id="update_write",
        layer="policy",
        artifact_path="configs/operational_policy_v13.json",
        candidate_version="v13",
        base_version="v12",
    )

    out_dir = tmp_path / "reports" / "update_observation"
    output_path = write_update_observation_memo(
        manager=manager,
        update_id="update_write",
        output_dir=out_dir,
    )

    assert output_path == out_dir / "update_write.json"
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["update_id"] == "update_write"
    assert payload["source"] == "update_observation_memo_v01"


def test_build_memo_raises_key_error_for_unknown_update_id(tmp_path: Path) -> None:
    manager = UpdateManagerV01(tmp_path / "update_registry_v01.json")

    with pytest.raises(KeyError):
        build_update_observation_memo(manager=manager, update_id="missing_update")
