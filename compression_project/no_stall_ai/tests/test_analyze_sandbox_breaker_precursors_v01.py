from __future__ import annotations

import json
from pathlib import Path

import no_stall_ai.no_stall.research.analyze_sandbox_breaker_precursors_v01 as mod


def test_analyze_sandbox_breaker_precursors_v01_outputs_summary_and_csv(tmp_path: Path) -> None:
    seed_dir = tmp_path / "sandbox_breaker" / "seed_001"
    seed_dir.mkdir(parents=True, exist_ok=True)

    event_rows = [
        {
            "generation": 1,
            "exploration_entropy": 1.00,
            "destruction_count_cycle": 0,
            "settling_window_active": False,
            "dominance_change": False,
            "sandbox_dominance": "random_policy",
        },
        {
            "generation": 2,
            "exploration_entropy": 0.95,
            "destruction_count_cycle": 1,
            "settling_window_active": False,
            "dominance_change": False,
            "sandbox_dominance": "random_policy",
        },
        {
            "generation": 3,
            "exploration_entropy": 1.10,
            "destruction_count_cycle": 0,
            "settling_window_active": True,
            "dominance_change": True,
            "sandbox_dominance": "weight_mutation",
        },
        {
            "generation": 4,
            "exploration_entropy": 1.08,
            "destruction_count_cycle": 0,
            "settling_window_active": True,
            "dominance_change": False,
            "sandbox_dominance": "weight_mutation",
        },
    ]
    (seed_dir / "sandbox_breaker_event_log_v01.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in event_rows) + "\n",
        encoding="utf-8",
    )
    (seed_dir / "jump_events_v01.json").write_text(
        json.dumps(
            {
                "micro_events": [
                    {"cycle": 3, "gain": 0.01, "sandbox": "random_policy", "after_destruction": True},
                    {"cycle": 4, "gain": 0.02, "sandbox": "weight_mutation", "after_dominance_change": True},
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    out_json = tmp_path / "precursor_summary.json"
    out_csv = tmp_path / "precursor_table.csv"
    payload = mod.analyze_sandbox_breaker_precursors_v01(
        benchmark_dir=str(tmp_path),
        output_json=str(out_json),
        output_csv=str(out_csv),
        late_cycle_threshold=3,
        recent_window=2,
    )

    assert out_json.exists()
    assert out_csv.exists()
    assert payload["kpi"]["jump_event_count"] == 2
    assert "C_TO_M" in payload["by_jump_type"]
    assert "D_TO_M" in payload["by_jump_type"]
    assert payload["by_jump_type"]["C_TO_M"]["mean_jump_gain"] == 0.02
    assert payload["by_jump_type"]["D_TO_M"]["mean_jump_gain"] == 0.01
