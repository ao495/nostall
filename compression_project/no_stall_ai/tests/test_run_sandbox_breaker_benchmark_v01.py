from __future__ import annotations

from pathlib import Path

import no_stall_ai.no_stall.research.run_sandbox_breaker_benchmark_v01 as mod


def test_run_sandbox_breaker_benchmark_v01_writes_summary_and_csv(tmp_path: Path, monkeypatch) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        enabled = bool(kwargs.get("sandbox_breaker_enabled", False))
        seed = int(kwargs.get("sandbox_breaker_seed", 0))
        best = 0.60 + (0.01 * (seed % 3)) + (0.05 if enabled else 0.0)
        return {
            "kpi": {"best_selection_score": best},
            "civilizations": [
                {"law_candidate_count": 2},
                {"law_candidate_count": 1},
            ],
            "sandbox_breaker": {
                "avg_exploration_entropy": 0.7 if enabled else 0.0,
                "total_migration_count": 10 if enabled else 0,
                "destruction_rate": 0.4 if enabled else 0.0,
                "sandbox_dominance": "novelty" if enabled else "",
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
    assert payload["by_mode"]["baseline"]["run_count"] == 2
    assert payload["by_mode"]["sandbox_breaker"]["run_count"] == 2
    assert payload["comparison"]["destruction_rate_mean_delta"] > 0.0
    assert payload["comparison"]["exploration_entropy_mean_delta"] > 0.0
