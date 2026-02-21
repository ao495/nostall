from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_convergence_anomaly_v03 import (
    build_convergence_anomaly_v03,
    evaluate_convergence_anomaly_v03,
)


def test_convergence_anomaly_v03_critical(tmp_path: Path) -> None:
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    out = tmp_path / "convergence_anomaly_v03.json"
    rows = [
        {"timestamp": "2026-02-20T00:00:00+00:00", "stability_score": 0.72, "final_quality_score": 0.70},
        {"timestamp": "2026-02-21T00:00:00+00:00", "stability_score": 0.66, "final_quality_score": 0.62},
        {"timestamp": "2026-02-22T00:00:00+00:00", "stability_score": 0.52, "final_quality_score": 0.54},
    ]
    hist.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    build_convergence_anomaly_v03(history_jsonl=hist, output_json=out, window_days=7)
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("status") == "Critical"
    assert payload.get("instant_drop") is True


def test_convergence_anomaly_v03_downward_warning() -> None:
    rows = [
        {"stability_score": 0.82, "final_quality_score": 0.81},
        {"stability_score": 0.76, "final_quality_score": 0.78},
        {"stability_score": 0.71, "final_quality_score": 0.74},
    ]
    payload = evaluate_convergence_anomaly_v03(rows, window_days=7)
    assert payload.get("downward_trend") is True
    assert payload.get("status") in {"Warning", "Critical"}

