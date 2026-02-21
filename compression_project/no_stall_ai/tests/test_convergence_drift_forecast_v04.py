from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_convergence_drift_forecast_v04 import (
    build_convergence_drift_forecast_v04,
    evaluate_convergence_drift_forecast_v04,
)


def test_convergence_drift_forecast_v04_high(tmp_path: Path) -> None:
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    anomaly = tmp_path / "convergence_anomaly_v03.json"
    out = tmp_path / "convergence_drift_forecast_v04.json"
    drift_hist = tmp_path / "convergence_drift_history_v04.jsonl"
    rows = [
        {"stability_score": 0.90, "variance_score": 0.90, "monotonicity_score": 0.90, "contradiction_score": 0.90, "final_quality_score": 0.90, "steps_score": 0.90},
        {"stability_score": 0.75, "variance_score": 0.70, "monotonicity_score": 0.72, "contradiction_score": 0.70, "final_quality_score": 0.74, "steps_score": 0.78},
        {"stability_score": 0.58, "variance_score": 0.55, "monotonicity_score": 0.50, "contradiction_score": 0.55, "final_quality_score": 0.57, "steps_score": 0.60},
    ]
    hist.write_text(
        "\n".join(
            json.dumps({"timestamp": f"2026-02-2{i}T00:00:00+00:00", **r}, ensure_ascii=False)
            for i, r in enumerate(rows)
        )
        + "\n",
        encoding="utf-8",
    )
    anomaly.write_text(
        json.dumps(
            {
                "status": "Critical",
                "instant_drop": True,
                "downward_trend": True,
                "component_anomaly": {"variance": True, "monotonicity": True, "contradiction": False},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    build_convergence_drift_forecast_v04(
        history_jsonl=hist,
        anomaly_json=anomaly,
        output_json=out,
        output_history_jsonl=drift_hist,
        window_days=7,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("level") in {"High", "Medium"}
    assert float(payload.get("likelihood", 0.0)) >= 0.45
    lines = [ln for ln in drift_hist.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    hist_payload = json.loads(lines[0])
    assert float(hist_payload.get("likelihood", 0.0)) >= 0.45
    assert hist_payload.get("level") in {"High", "Medium"}


def test_convergence_drift_forecast_v04_low() -> None:
    rows = [
        {"stability_score": 0.85, "variance_score": 0.85, "monotonicity_score": 0.85, "contradiction_score": 0.90, "final_quality_score": 0.84, "steps_score": 0.80},
        {"stability_score": 0.86, "variance_score": 0.86, "monotonicity_score": 0.86, "contradiction_score": 0.90, "final_quality_score": 0.85, "steps_score": 0.80},
        {"stability_score": 0.87, "variance_score": 0.87, "monotonicity_score": 0.87, "contradiction_score": 0.90, "final_quality_score": 0.86, "steps_score": 0.80},
    ]
    anomaly = {"status": "OK", "instant_drop": False, "downward_trend": False, "component_anomaly": {}}
    payload = evaluate_convergence_drift_forecast_v04(rows, anomaly, window_days=7)
    assert payload.get("level") == "Low"
    assert float(payload.get("likelihood", 0.0)) < 0.45
