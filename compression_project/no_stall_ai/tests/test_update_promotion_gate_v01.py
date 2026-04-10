from __future__ import annotations

import json
from pathlib import Path

from no_stall.update_promotion_gate_v01 import (
    evaluate_update_promotion_gate,
    evaluate_update_promotion_gate_from_file,
)


def test_gate_returns_candidate_when_sample_count_is_small() -> None:
    payload = {
        "update_id": "u100",
        "candidate_decision": "go",
        "reason_codes": ["shadow_gate_passed"],
        "evidence": {
            "sample_count": 2,
            "improvement_rate": 0.95,
            "regression_rate": 0.0,
            "mean_delta": 0.4,
        },
    }

    result = evaluate_update_promotion_gate(promotion_input=payload, min_samples_for_decision=5)
    assert result["decision"] == "candidate"
    assert result["reason"] == "sample_count_below_threshold"


def test_gate_returns_hold_when_regression_is_high() -> None:
    payload = {
        "update_id": "u101",
        "candidate_decision": "go",
        "reason_codes": [],
        "evidence": {
            "sample_count": 10,
            "improvement_rate": 0.9,
            "regression_rate": 0.35,
            "mean_delta": 0.1,
        },
    }

    result = evaluate_update_promotion_gate(promotion_input=payload, max_regression_rate_for_go=0.2)
    assert result["decision"] == "hold"
    assert result["reason"] == "regression_rate_above_threshold"


def test_gate_returns_go_when_improvement_is_good_and_regression_is_safe() -> None:
    payload = {
        "update_id": "u102",
        "candidate_decision": "candidate",
        "reason_codes": ["candidate_threshold_met"],
        "evidence": {
            "sample_count": 10,
            "improvement_rate": 0.8,
            "regression_rate": 0.1,
            "mean_delta": 0.2,
        },
    }

    result = evaluate_update_promotion_gate(
        promotion_input=payload,
        min_samples_for_decision=5,
        min_improvement_rate_for_go=0.7,
        max_regression_rate_for_go=0.2,
    )
    assert result["decision"] == "go"
    assert result["reason"] == "improvement_rate_meets_threshold"


def test_gate_returns_candidate_when_improvement_is_low() -> None:
    payload = {
        "update_id": "u103",
        "candidate_decision": "hold",
        "reason_codes": ["not_evaluated"],
        "evidence": {
            "sample_count": 8,
            "improvement_rate": 0.4,
            "regression_rate": 0.05,
            "mean_delta": 0.01,
        },
    }

    result = evaluate_update_promotion_gate(
        promotion_input=payload,
        min_samples_for_decision=5,
        min_improvement_rate_for_go=0.7,
        max_regression_rate_for_go=0.2,
    )
    assert result["decision"] == "candidate"
    assert result["reason"] == "improvement_rate_below_threshold"


def test_gate_from_file_writes_output_json(tmp_path: Path) -> None:
    input_path = tmp_path / "promotion_input.json"
    input_path.write_text(
        json.dumps(
            {
                "update_id": "u104",
                "candidate_decision": "go",
                "reason_codes": ["shadow_gate_passed"],
                "evidence": {
                    "sample_count": 6,
                    "improvement_rate": 0.8,
                    "regression_rate": 0.1,
                    "mean_delta": 0.2,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    out_path = evaluate_update_promotion_gate_from_file(
        promotion_input_path=input_path,
        output_dir=tmp_path / "reports" / "update_promotion_gate",
    )
    assert out_path.name == "u104.json"

    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert payload["source"] == "update_promotion_gate_v01"
    assert payload["decision"] in {"go", "hold", "candidate"}
