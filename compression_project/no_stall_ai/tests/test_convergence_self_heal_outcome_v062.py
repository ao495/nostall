from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_convergence_self_heal_outcome_v062 import (
    build_self_heal_outcome_v062,
    evaluate_self_heal_outcome_v062,
)


def test_convergence_self_heal_outcome_v062_success() -> None:
    payload = evaluate_self_heal_outcome_v062(
        before_forecast={"likelihood": 0.80, "level": "High"},
        before_anomaly={"status": "Critical"},
        after_forecast={"likelihood": 0.60, "level": "Medium"},
        after_anomaly={"status": "Warning"},
        applied={"triggered": True, "applied": {"rerun_converge_v01": True}},
    )
    assert payload.get("triggered") is True
    assert payload.get("outcome") == "success"
    assert payload.get("delta", {}).get("likelihood", 0.0) < 0.0
    assert payload.get("delta", {}).get("level_score", 0) <= -1


def test_convergence_self_heal_outcome_v062_not_triggered(tmp_path: Path) -> None:
    before_forecast = tmp_path / "before_forecast.json"
    before_anomaly = tmp_path / "before_anomaly.json"
    after_forecast = tmp_path / "after_forecast.json"
    after_anomaly = tmp_path / "after_anomaly.json"
    applied = tmp_path / "applied.json"
    out = tmp_path / "outcome.json"

    before_forecast.write_text(json.dumps({"likelihood": 0.15, "level": "Low"}), encoding="utf-8")
    before_anomaly.write_text(json.dumps({"status": "OK"}), encoding="utf-8")
    after_forecast.write_text(json.dumps({"likelihood": 0.20, "level": "Low"}), encoding="utf-8")
    after_anomaly.write_text(json.dumps({"status": "OK"}), encoding="utf-8")
    applied.write_text(
        json.dumps({"triggered": False, "applied": {"rerun_converge_v01": False}}),
        encoding="utf-8",
    )

    build_self_heal_outcome_v062(
        before_forecast_json=before_forecast,
        before_anomaly_json=before_anomaly,
        after_forecast_json=after_forecast,
        after_anomaly_json=after_anomaly,
        applied_json=applied,
        output_json=out,
    )
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result.get("outcome") == "not_triggered"
    assert result.get("triggered") is False
