from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_convergence_self_heal_history_v063 import (
    append_self_heal_outcome_history_v063,
)


def test_convergence_self_heal_history_v063_append(tmp_path: Path) -> None:
    outcome = tmp_path / "outcome.json"
    self_heal = tmp_path / "self_heal.json"
    applied = tmp_path / "applied.json"
    bf = tmp_path / "before_forecast.json"
    ba = tmp_path / "before_anomaly.json"
    af = tmp_path / "after_forecast.json"
    aa = tmp_path / "after_anomaly.json"
    hist = tmp_path / "heal_history.jsonl"

    outcome.write_text(
        json.dumps({"outcome": "partial", "delta": {"likelihood": -0.03, "anomaly_score": 1, "level_score": -1}}),
        encoding="utf-8",
    )
    self_heal.write_text(json.dumps({"severity": "medium"}), encoding="utf-8")
    applied.write_text(
        json.dumps(
            {
                "applied": {
                    "rerun_converge_v01": True,
                    "reset_filter_weights": False,
                    "heal_depth_boost": 1,
                    "max_retries_per_task": 2,
                }
            }
        ),
        encoding="utf-8",
    )
    bf.write_text(json.dumps({"likelihood": 0.55, "level": "Medium", "drivers": ["variance_up"]}), encoding="utf-8")
    ba.write_text(json.dumps({"status": "Warning"}), encoding="utf-8")
    af.write_text(json.dumps({"likelihood": 0.48, "level": "Low", "drivers": ["variance_up"]}), encoding="utf-8")
    aa.write_text(json.dumps({"status": "OK"}), encoding="utf-8")

    row = append_self_heal_outcome_history_v063(
        outcome_json=outcome,
        self_heal_json=self_heal,
        applied_json=applied,
        before_forecast_json=bf,
        before_anomaly_json=ba,
        after_forecast_json=af,
        after_anomaly_json=aa,
        output_history_jsonl=hist,
    )

    assert hist.exists()
    saved = json.loads(hist.read_text(encoding="utf-8").strip())
    assert row.get("effectiveness") == "partial"
    assert saved.get("action", {}).get("rerun") is True
    assert saved.get("before", {}).get("drivers") == ["variance_up"]
    assert "likelihood_diff" in (saved.get("delta", {}) or {})
