from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_civilization_insight_trend_v211 import (
    build_civilization_insight_trend_v211,
)


def test_civilization_insight_trend_v211_builds_and_appends(tmp_path: Path) -> None:
    insight = tmp_path / "convergence_parallel_civilization_insight_v21.json"
    history = tmp_path / "convergence_parallel_civilization_insight_history_v211.jsonl"
    out = tmp_path / "convergence_parallel_civilization_insight_trend_v211.json"

    insight.write_text(
        json.dumps(
            {
                "version": "v2.1",
                "status": "watch",
                "flags": ["over_specialized"],
                "metrics": {
                    "generation": 3,
                    "population_size": 10,
                    "diversity_ratio": 0.44,
                    "depth_heavy_ratio": 0.82,
                    "reset_heavy_ratio": 0.70,
                    "conservative_ratio": 0.20,
                    "dominance_gap": 0.18,
                    "selection_concentration": 0.50,
                    "newborn_ratio": 0.30,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    build_civilization_insight_trend_v211(
        insight_json=insight,
        history_jsonl=history,
        output_json=out,
        window_days=7,
    )

    assert history.exists()
    lines = [ln for ln in history.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("version") == "v2.1.2"
    assert "trend" in payload
    assert "latest" in payload
    assert "avg_7d" in payload
    assert "slopes_7d" in payload
    assert "collapse_risk" in payload
    assert "trend_adjustments" in payload
    assert isinstance(payload.get("trend_flags", []), list)
