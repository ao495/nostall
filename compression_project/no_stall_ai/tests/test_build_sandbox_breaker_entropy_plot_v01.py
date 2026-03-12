from __future__ import annotations

import json
from pathlib import Path

import no_stall_ai.no_stall.research.build_sandbox_breaker_entropy_plot_v01 as mod


def test_build_sandbox_breaker_entropy_plot_v01_outputs_files(tmp_path: Path) -> None:
    run_base_1 = tmp_path / "runs" / "baseline" / "seed_001" / "multi_civ_summary_v01.json"
    run_base_2 = tmp_path / "runs" / "baseline" / "seed_002" / "multi_civ_summary_v01.json"
    run_sb_1 = tmp_path / "runs" / "sandbox_breaker" / "seed_001" / "multi_civ_summary_v01.json"
    run_sb_2 = tmp_path / "runs" / "sandbox_breaker" / "seed_002" / "multi_civ_summary_v01.json"
    for path in (run_base_1, run_base_2, run_sb_1, run_sb_2):
        path.parent.mkdir(parents=True, exist_ok=True)

    base_summary = {
        "generation_competition": [
            {"generation": 1, "winner_selection_score": 0.5},
            {"generation": 2, "winner_selection_score": 0.52},
            {"generation": 3, "winner_selection_score": 0.53},
        ]
    }
    sb_summary_1 = {
        "generation_competition": [
            {"generation": 1, "winner_selection_score": 0.5},
            {"generation": 2, "winner_selection_score": 0.7},
            {"generation": 3, "winner_selection_score": 0.73},
        ],
        "sandbox_breaker": {
            "generations": [
                {"generation": 1, "exploration_entropy": 0.4, "sandbox_dominance": "novelty", "destruction_count_cycle": 0},
                {"generation": 2, "exploration_entropy": 0.8, "sandbox_dominance": "performance", "destruction_count_cycle": 1},
                {"generation": 3, "exploration_entropy": 0.6, "sandbox_dominance": "performance", "destruction_count_cycle": 0},
            ]
        },
    }
    sb_summary_2 = {
        "generation_competition": [
            {"generation": 1, "winner_selection_score": 0.51},
            {"generation": 2, "winner_selection_score": 0.71},
            {"generation": 3, "winner_selection_score": 0.74},
        ],
        "sandbox_breaker": {
            "generations": [
                {"generation": 1, "exploration_entropy": 0.5, "sandbox_dominance": "novelty", "destruction_count_cycle": 0},
                {"generation": 2, "exploration_entropy": 0.7, "sandbox_dominance": "novelty", "destruction_count_cycle": 0},
                {"generation": 3, "exploration_entropy": 0.7, "sandbox_dominance": "performance", "destruction_count_cycle": 0},
            ]
        },
    }
    run_base_1.write_text(json.dumps(base_summary, ensure_ascii=False), encoding="utf-8")
    run_base_2.write_text(json.dumps(base_summary, ensure_ascii=False), encoding="utf-8")
    run_sb_1.write_text(json.dumps(sb_summary_1, ensure_ascii=False), encoding="utf-8")
    run_sb_2.write_text(json.dumps(sb_summary_2, ensure_ascii=False), encoding="utf-8")
    (run_sb_1.parent / "jump_events_v01.json").write_text(
        json.dumps(
            {
                "events": [{"cycle": 2, "jump_magnitude": 0.2, "sandbox": "performance", "post_entropy": 0.8}],
                "micro_events": [{"cycle": 3, "gain": 0.03, "sandbox": "performance", "entropy": 0.6}],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (run_sb_2.parent / "jump_events_v01.json").write_text(
        json.dumps({"events": [], "micro_events": []}, ensure_ascii=False),
        encoding="utf-8",
    )

    benchmark = {
        "rows": [
            {"mode": "baseline", "summary_json": str(run_base_1)},
            {"mode": "baseline", "summary_json": str(run_base_2)},
            {"mode": "sandbox_breaker", "summary_json": str(run_sb_1)},
            {"mode": "sandbox_breaker", "summary_json": str(run_sb_2)},
        ],
        "comparison": {"exploration_entropy_mean_delta": 0.3, "jump_frequency_mean_delta": 0.1},
    }
    bench_path = tmp_path / "benchmark_summary.json"
    bench_path.write_text(json.dumps(benchmark, ensure_ascii=False), encoding="utf-8")

    out_json = tmp_path / "entropy_plot_v01.json"
    out_html = tmp_path / "entropy_plot_v01.html"
    payload = mod.build_sandbox_breaker_entropy_plot_v01(
        benchmark_summary_json=str(bench_path),
        output_json=str(out_json),
        output_html=str(out_html),
    )

    assert out_json.exists()
    assert out_html.exists()
    assert payload["series"]["baseline_mean_entropy"] == [0.0, 0.0, 0.0]
    assert payload["series"]["sandbox_breaker_mean_entropy"] == [0.45, 0.75, 0.6499999999999999]
    assert len(payload["overlay"]["sandbox_breaker"]["destruction"]) == 1
    assert len(payload["overlay"]["sandbox_breaker"]["dominance_change"]) == 1
    assert len(payload["overlay"]["sandbox_breaker"]["jump"]) == 1
    assert len(payload["overlay"]["sandbox_breaker"]["micro_jump"]) == 1
