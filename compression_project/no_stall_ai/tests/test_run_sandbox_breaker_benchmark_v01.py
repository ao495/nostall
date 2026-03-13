from __future__ import annotations

import json
from pathlib import Path

import no_stall_ai.no_stall.research.run_sandbox_breaker_benchmark_v01 as mod


def test_run_sandbox_breaker_benchmark_v01_writes_summary_and_csv(tmp_path: Path, monkeypatch) -> None:
    captured = []

    def _fake_run_parallel_civilizations_v01(**kwargs):
        captured.append(dict(kwargs))
        enabled = bool(kwargs.get("sandbox_breaker_enabled", False))
        seed = int(kwargs.get("sandbox_breaker_seed", 0))
        best = 0.60 + (0.01 * (seed % 3)) + (0.05 if enabled else 0.0)
        if enabled:
            generation_competition = [
                {"generation": 1, "winner_selection_score": 0.50},
                {"generation": 2, "winner_selection_score": 0.51},
                {"generation": 3, "winner_selection_score": 0.76},
                {"generation": 4, "winner_selection_score": 0.77},
            ]
            sb_gens = [
                {"generation": 1, "exploration_entropy": 0.45, "destruction_count_cycle": 0, "sandbox_dominance": "novelty"},
                {"generation": 2, "exploration_entropy": 0.30, "destruction_count_cycle": 1, "sandbox_dominance": "mutation"},
                {"generation": 3, "exploration_entropy": 0.80, "destruction_count_cycle": 0, "sandbox_dominance": "performance"},
                {"generation": 4, "exploration_entropy": 0.70, "destruction_count_cycle": 0, "sandbox_dominance": "performance"},
            ]
        else:
            generation_competition = [
                {"generation": 1, "winner_selection_score": 0.50},
                {"generation": 2, "winner_selection_score": 0.52},
                {"generation": 3, "winner_selection_score": 0.53},
                {"generation": 4, "winner_selection_score": 0.54},
            ]
            sb_gens = []
        return {
            "kpi": {"best_selection_score": best},
            "generation_competition": generation_competition,
            "civilizations": [
                {"law_candidate_count": 2},
                {"law_candidate_count": 1},
            ],
            "sandbox_breaker": {
                "avg_exploration_entropy": 0.7 if enabled else 0.0,
                "total_migration_count": 10 if enabled else 0,
                "destruction_rate": 0.4 if enabled else 0.0,
                "sandbox_dominance": "novelty" if enabled else "",
                "generations": sb_gens,
            },
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)

    payload = mod.run_sandbox_breaker_benchmark_v01(
        output_dir=str(tmp_path / "bench"),
        cycles=4,
        seed_count=2,
        base_seed=10,
        civilization_count=3,
        max_parallel=2,
        max_cycles=1,
    )

    out_dir = tmp_path / "bench"
    assert (out_dir / "benchmark_summary.json").exists()
    assert (out_dir / "benchmark_table.csv").exists()
    assert (out_dir / "jump_events.json").exists()
    assert payload["by_mode"]["baseline"]["run_count"] == 2
    assert payload["by_mode"]["sandbox_breaker"]["run_count"] == 2
    assert payload["comparison"]["destruction_rate_mean_delta"] > 0.0
    assert payload["comparison"]["exploration_entropy_mean_delta"] > 0.0
    assert payload["comparison"]["jump_frequency_mean_delta"] > 0.0
    assert payload["comparison"]["micro_jump_count_mean_delta"] > 0.0
    assert payload["comparison"]["micro_jump_frequency_mean_delta"] > 0.0
    assert payload["comparison"]["micro_jump_mean_gain_delta"] >= 0.0
    sb_rows = [row for row in payload["rows"] if row["mode"] == "sandbox_breaker"]
    assert sb_rows
    assert sb_rows[0]["sandbox_dominance"] == "novelty"
    assert sb_rows[0]["micro_jump_count"] > 0
    assert sb_rows[0]["micro_jump_mean_gain"] > 0.0
    jump_payload = json.loads((out_dir / "sandbox_breaker" / "seed_010" / "jump_events_v01.json").read_text(encoding="utf-8"))
    assert len(jump_payload["micro_events"]) > 0

    fast_payload = mod.run_sandbox_breaker_benchmark_v01(
        output_dir=str(tmp_path / "bench_fast"),
        cycles=4,
        seed_count=1,
        base_seed=10,
        civilization_count=9,
        max_parallel=4,
        workers=6,
        top_k=7,
        branch_run_limit=9,
        branch_time_limit_sec=20.0,
        max_cycles=1,
        fast_benchmark=True,
    )

    assert fast_payload["config"]["fast_benchmark"] is True
    assert fast_payload["config"]["micro_jump_threshold"] == 0.001
    assert fast_payload["config"]["sandbox_breaker_post_switch_settling_cycles"] == 2
    assert fast_payload["config"]["sandbox_breaker_post_switch_refinement_cycles"] == 0
    assert fast_payload["config"]["sandbox_breaker_post_switch_threshold_break_bias_cycles"] == 0
    fast_calls = [c for c in captured if "sandbox_breaker_enabled" in c][-2:]
    assert all(int(c["civilization_count"]) == 3 for c in fast_calls)
    assert all(int(c["max_parallel"]) == 1 for c in fast_calls)
    assert all(int(c["workers"]) == 1 for c in fast_calls)
    assert all(int(c["top_k"]) == 2 for c in fast_calls)
    assert all(int(c["branch_run_limit"]) == 2 for c in fast_calls)
    assert all(int(c["sandbox_breaker_post_switch_settling_cycles"]) == 2 for c in fast_calls)
    assert all(abs(float(c["sandbox_breaker_post_switch_destruction_scale"]) - 0.3) < 1e-9 for c in fast_calls)
    assert all(abs(float(c["sandbox_breaker_post_switch_migration_scale"]) - 0.5) < 1e-9 for c in fast_calls)
    assert all(int(c["sandbox_breaker_post_switch_refinement_cycles"]) == 0 for c in fast_calls)
    assert all(abs(float(c["sandbox_breaker_post_switch_refinement_mutation_scale"]) - 0.5) < 1e-9 for c in fast_calls)
    assert all(int(c["sandbox_breaker_post_switch_refinement_branch_bonus"]) == 1 for c in fast_calls)
    assert all(int(c["sandbox_breaker_post_switch_threshold_break_bias_cycles"]) == 0 for c in fast_calls)
    assert all(abs(float(c["sandbox_breaker_post_switch_threshold_break_score_bonus"]) - 0.0) < 1e-9 for c in fast_calls)

    ultra_payload = mod.run_sandbox_breaker_benchmark_v01(
        output_dir=str(tmp_path / "bench_ultra"),
        cycles=4,
        seed_count=1,
        base_seed=10,
        civilization_count=9,
        max_parallel=4,
        workers=6,
        top_k=7,
        branch_run_limit=9,
        branch_time_limit_sec=20.0,
        max_cycles=1,
        ultra_fast=True,
    )

    assert ultra_payload["config"]["ultra_fast"] is True
    ultra_calls = [c for c in captured if "sandbox_breaker_enabled" in c][-2:]
    assert all(int(c["civilization_count"]) == 3 for c in ultra_calls)
    assert all(int(c["max_parallel"]) == 1 for c in ultra_calls)
    assert all(int(c["workers"]) == 1 for c in ultra_calls)
    assert all(int(c["top_k"]) == 2 for c in ultra_calls)
    assert all(int(c["branch_run_limit"]) == 1 for c in ultra_calls)
    assert all(abs(float(c["branch_time_limit_sec"]) - 3.0) < 1e-9 for c in ultra_calls)
