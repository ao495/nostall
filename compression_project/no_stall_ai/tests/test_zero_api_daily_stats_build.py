from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_zero_api_daily_stats import build_zero_api_daily_stats


def test_zero_api_daily_stats_build(tmp_path: Path) -> None:
    log_path = tmp_path / "kernel_log.jsonl"
    state_path = tmp_path / "state.json"
    out = tmp_path / "zero_api_daily_stats.json"

    state_path.write_text(
        json.dumps(
            {
                "laws": {
                    "drift_correction_law": {"weight": 1.1},
                    "consistency_law": {"weight": 1.2},
                    "mode_selection_law": {"weight": 1.0},
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    lines = [
        {
            "input": {"timestamp": "2026-02-18T01:00:00+00:00"},
            "output": {
                "zero_api_comparison": {
                    "match": True,
                    "kernel_next_mode": "continue",
                    "zero_api_next_mode": "continue",
                },
                "zero_api_core": {"confidence": 0.8},
            },
        },
        {
            "input": {"timestamp": "2026-02-18T02:00:00+00:00"},
            "output": {
                "zero_api_comparison": {
                    "match": False,
                    "kernel_next_mode": "stabilize",
                    "zero_api_next_mode": "exploration",
                },
                "zero_api_core": {"confidence": 0.6},
            },
        },
    ]
    log_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines), encoding="utf-8")

    p = build_zero_api_daily_stats(
        log_path=log_path,
        state_path=state_path,
        output_json=out,
        target_date="2026-02-18",
    )
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["total"] == 2
    assert data["match"] == 1
    assert abs(data["match_rate"] - 0.5) < 1e-9

