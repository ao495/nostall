from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_zero_api_daily_stats import build_zero_api_daily_stats


def test_zero_api_heatmap_build_counts(tmp_path: Path) -> None:
    log_path = tmp_path / "kernel_log.jsonl"
    state_path = tmp_path / "state.json"
    out = tmp_path / "stats.json"
    state_path.write_text(json.dumps({"laws": {}}, ensure_ascii=False), encoding="utf-8")

    lines = [
        {
            "input": {"timestamp": "2026-02-18T01:00:00+00:00"},
            "output": {
                "zero_api_comparison": {
                    "match": False,
                    "kernel_next_mode": "stabilize",
                    "zero_api_next_mode": "exploration",
                },
                "zero_api_core": {"confidence": 0.5},
            },
        },
        {
            "input": {"timestamp": "2026-02-18T01:05:00+00:00"},
            "output": {
                "zero_api_comparison": {
                    "match": False,
                    "kernel_next_mode": "stabilize",
                    "zero_api_next_mode": "exploration",
                },
                "zero_api_core": {"confidence": 0.6},
            },
        },
        {
            "input": {"timestamp": "2026-02-18T02:00:00+00:00"},
            "output": {
                "zero_api_comparison": {
                    "match": True,
                    "kernel_next_mode": "converge",
                    "zero_api_next_mode": "converge",
                },
                "zero_api_core": {"confidence": 0.8},
            },
        },
    ]
    log_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines), encoding="utf-8")

    build_zero_api_daily_stats(
        log_path=log_path,
        state_path=state_path,
        output_json=out,
        target_date="2026-02-18",
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    hm = payload["divergence_heatmap"]
    assert hm["stabilize"]["exploration"] == 2
    assert hm["converge"]["converge"] == 1
    assert payload["total"] == 3

