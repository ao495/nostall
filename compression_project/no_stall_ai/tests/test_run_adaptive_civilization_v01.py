from __future__ import annotations

import json
from pathlib import Path

import no_stall_ai.no_stall.research.run_adaptive_civilization_v01 as mod


def test_run_adaptive_civilization_v01_controls_rates(tmp_path: Path, monkeypatch) -> None:
    call = {"n": 0}

    def _fake_run_parallel_civilizations_v01(**kwargs):
        call["n"] += 1
        n = call["n"]
        # 1: collapse, 2: stable, 3: cyclic
        if n == 1:
            best = 0.1
            winners = ["civ_01", "civ_01", "civ_01"]
        elif n == 2:
            best = 0.8
            winners = ["civ_01", "civ_01", "civ_01"]
        else:
            best = 0.8
            winners = ["civ_01", "civ_02", "civ_03"]
        return {
            "kpi": {"best_selection_score": best},
            "generation_competition": [
                {"winner_civilization_id": winners[0]},
                {"winner_civilization_id": winners[1]},
                {"winner_civilization_id": winners[2]},
            ],
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)

    control_log = tmp_path / "control_event_log_v01.jsonl"
    summary_json = tmp_path / "adaptive_civilization_summary_v01.json"
    payload = mod.run_adaptive_civilization_v01(
        cycles=3,
        migration_rate_init=0.05,
        merge_rate_init=0.05,
        rate_delta=0.01,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(control_log),
        output_summary_json=str(summary_json),
    )

    assert control_log.exists()
    assert summary_json.exists()
    assert payload["kpi"]["cycles"] == 3
    assert payload["kpi"]["collapse_count"] == 1
    assert payload["kpi"]["stable_count"] == 1
    assert payload["kpi"]["cyclic_count"] == 1

    rows = [json.loads(x) for x in control_log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 3
    assert rows[0]["action"] == "decrease_both"
    assert rows[1]["action"] == "increase_merge_bias"
    assert rows[2]["action"] == "hold"


def test_run_adaptive_civilization_v01_passes_sandbox_breaker_flags(tmp_path: Path, monkeypatch) -> None:
    captured: dict = {}

    def _fake_run_parallel_civilizations_v01(**kwargs):
        captured.update(kwargs)
        return {
            "kpi": {"best_selection_score": 0.7, "civilization_count": 4},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_02"},
                {"winner_civilization_id": "civ_03"},
            ],
            "observation_logs": {"innovation_event_count": 1},
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)

    payload = mod.run_adaptive_civilization_v01(
        cycles=1,
        generations=3,
        sandbox_breaker_enabled=True,
        sandbox_breaker_config_path="no_stall/research/sandbox_breaker/sandbox_config_v01.json",
        sandbox_breaker_seed=19,
        sandbox_breaker_score_blend_alpha=0.3,
        sandbox_breaker_migration_rate=0.15,
        sandbox_breaker_max_destructions_per_cycle=1,
        sandbox_breaker_post_switch_settling_cycles=2,
        sandbox_breaker_post_switch_destruction_scale=0.3,
        sandbox_breaker_post_switch_migration_scale=0.5,
        sandbox_breaker_post_switch_refinement_cycles=2,
        sandbox_breaker_post_switch_refinement_mutation_scale=0.5,
        sandbox_breaker_post_switch_refinement_branch_bonus=1,
        sandbox_breaker_post_switch_threshold_break_bias_cycles=2,
        sandbox_breaker_post_switch_threshold_break_score_bonus=0.2,
        sandbox_breaker_event_log_jsonl=str(tmp_path / "sandbox_breaker_event_log_v01.jsonl"),
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(tmp_path / "control_event_log_v01.jsonl"),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    assert captured["sandbox_breaker_enabled"] is True
    assert captured["sandbox_breaker_seed"] == 19
    assert abs(float(captured["sandbox_breaker_score_blend_alpha"]) - 0.3) < 1e-9
    assert abs(float(captured["sandbox_breaker_migration_rate"]) - 0.15) < 1e-9
    assert captured["sandbox_breaker_max_destructions_per_cycle"] == 1
    assert captured["sandbox_breaker_post_switch_settling_cycles"] == 2
    assert abs(float(captured["sandbox_breaker_post_switch_destruction_scale"]) - 0.3) < 1e-9
    assert abs(float(captured["sandbox_breaker_post_switch_migration_scale"]) - 0.5) < 1e-9
    assert captured["sandbox_breaker_post_switch_refinement_cycles"] == 2
    assert abs(float(captured["sandbox_breaker_post_switch_refinement_mutation_scale"]) - 0.5) < 1e-9
    assert captured["sandbox_breaker_post_switch_refinement_branch_bonus"] == 1
    assert captured["sandbox_breaker_post_switch_threshold_break_bias_cycles"] == 2
    assert abs(float(captured["sandbox_breaker_post_switch_threshold_break_score_bonus"]) - 0.2) < 1e-9
    assert payload["config"]["sandbox_breaker_enabled"] is True


def test_run_adaptive_civilization_v01_innovation_band_control(tmp_path: Path, monkeypatch) -> None:
    call = {"n": 0}

    def _fake_run_parallel_civilizations_v01(**kwargs):
        call["n"] += 1
        n = call["n"]
        # generations=10 in this test:
        # cycle1 density=0.0 (< low) -> innovation_increase
        # cycle2 density=0.2 (> high) -> innovation_decrease
        # cycle3 density=0.1 (in band) -> phase rule (stable -> increase_merge_bias)
        innovation_count = 0 if n == 1 else (2 if n == 2 else 1)
        return {
            "kpi": {"best_selection_score": 0.8},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "observation_logs": {"innovation_event_count": innovation_count},
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)

    control_log = tmp_path / "control_event_log_v01.jsonl"
    payload = mod.run_adaptive_civilization_v01(
        cycles=3,
        generations=10,
        migration_rate_init=0.05,
        merge_rate_init=0.05,
        rate_delta=0.01,
        innovation_density_target_low=0.05,
        innovation_density_target_high=0.15,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(control_log),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    rows = [json.loads(x) for x in control_log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 3
    assert rows[0]["action"] == "innovation_increase"
    assert rows[1]["action"] == "innovation_decrease"
    assert rows[2]["action"] == "increase_merge_bias"
    assert rows[0]["target_band"] == [0.05, 0.15]
    assert rows[0]["error"] > 0.0
    assert rows[0]["action_gain"] > 0.0
    assert "avg_innovation_density" in payload["kpi"]


def test_run_adaptive_civilization_v01_multi_objective_adjust(tmp_path: Path, monkeypatch) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        return {
            "kpi": {"best_selection_score": 0.8, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "speciation": {"species_count": 1},
            "observation_logs": {"innovation_event_count": 1},
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)

    control_log = tmp_path / "control_event_log_v01.jsonl"
    mod.run_adaptive_civilization_v01(
        cycles=1,
        generations=10,
        migration_rate_init=0.05,
        merge_rate_init=0.05,
        rate_delta=0.01,
        innovation_density_target_low=0.05,
        innovation_density_target_high=0.15,
        diversity_target_low=0.30,
        diversity_target_high=0.80,
        fitness_target_low=0.60,
        fitness_target_high=0.95,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(control_log),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )
    rows = [json.loads(x) for x in control_log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    row = rows[0]
    assert row["action"] == "multi_objective_adjust"
    assert "objective_errors" in row
    assert "weighted_error" in row
    assert row["weighted_signals"]["migration"] > 0.0


def test_run_adaptive_civilization_v01_branch_explorer_merge(tmp_path: Path, monkeypatch) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        return {
            "kpi": {"best_selection_score": 0.7, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_02"},
            ],
            "speciation": {"species_count": 2},
            "observation_logs": {"innovation_event_count": 1},
        }

    def _fake_branch_explorer(**kwargs):
        return {
            "fork_count": 4,
            "ranking": {
                "winners": [
                    {"branch_state_id": "x1", "score": 0.8, "migration_rate": 0.20, "merge_rate": 0.10},
                    {"branch_state_id": "x2", "score": 0.2, "migration_rate": 0.00, "merge_rate": 0.30},
                ]
            },
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)
    monkeypatch.setattr(mod, "run_civilization_branch_explorer_v01", _fake_branch_explorer)

    control_log = tmp_path / "control_event_log_v01.jsonl"
    payload = mod.run_adaptive_civilization_v01(
        cycles=1,
        generations=10,
        migration_rate_init=0.05,
        merge_rate_init=0.05,
        branch_explorer_enabled=True,
        branch_fork_count=4,
        branch_top_k=2,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(control_log),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    assert payload["config"]["branch_explorer_enabled"] is True
    assert "final_state_id" in payload
    assert payload["in_memory_state_stats"]["state_count"] >= 2

    rows = [json.loads(x) for x in control_log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    be = rows[0]["branch_explorer"]
    assert be["enabled"] is True
    assert be["winner_count"] == 2
    # from weighted merge in fake winners: mig=0.16 merge=0.14
    assert abs(float(be["merged_migration_rate"]) - 0.16) < 1e-6
    assert abs(float(be["merged_merge_rate"]) - 0.14) < 1e-6
    assert "selection_score_total" in rows[0]
    assert "score_contrib" in rows[0]
    assert "validated_contrib" in rows[0]
    assert "law_contrib" in rows[0]
    assert "tput_contrib" in rows[0]
    assert "breach_contrib" in rows[0]


def test_run_adaptive_civilization_v01_respects_migration_floor(tmp_path: Path, monkeypatch) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        # Keep a stable phase with poor fitness so migration tends to decrease.
        return {
            "kpi": {"best_selection_score": 0.1, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "speciation": {"species_count": 1},
            "observation_logs": {"innovation_event_count": 0},
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)

    payload = mod.run_adaptive_civilization_v01(
        cycles=5,
        generations=4,
        migration_rate_init=0.02,
        migration_rate_floor=0.02,
        merge_rate_init=0.05,
        rate_delta=0.05,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(tmp_path / "control_event_log_v01.jsonl"),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    assert payload["kpi"]["final_migration_rate"] >= 0.02
    for row in payload.get("events", []):
        assert float(row.get("migration_rate_after", 0.0)) >= 0.02


def test_run_adaptive_civilization_v01_branch_variance_objective(tmp_path: Path, monkeypatch) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        return {
            "kpi": {"best_selection_score": 0.8, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "speciation": {"species_count": 2},
            "observation_logs": {"innovation_event_count": 1},
        }

    def _fake_branch_explorer(**kwargs):
        return {
            "fork_count": 4,
            "ranking": {
                "winners": [
                    {"branch_state_id": "x1", "score": 0.9, "migration_rate": 0.20, "merge_rate": 0.10},
                    {"branch_state_id": "x2", "score": 0.1, "migration_rate": 0.00, "merge_rate": 0.30},
                ],
                "ranked": [
                    {"branch_state_id": "x1", "score": 0.9},
                    {"branch_state_id": "x2", "score": 0.1},
                    {"branch_state_id": "x3", "score": 0.5},
                ],
            },
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)
    monkeypatch.setattr(mod, "run_civilization_branch_explorer_v01", _fake_branch_explorer)

    control_log = tmp_path / "control_event_log_v01.jsonl"
    payload = mod.run_adaptive_civilization_v01(
        cycles=2,
        generations=10,
        branch_explorer_enabled=True,
        branch_fork_count=4,
        branch_top_k=2,
        branch_ladder_jitter=0.004,
        branch_ladder_shape_jitter=0.006,
        branch_ladder_scale_min=0.9,
        branch_ladder_scale_max=1.1,
        innovation_density_target_low=0.0,
        innovation_density_target_high=1.0,
        diversity_target_low=0.0,
        diversity_target_high=1.0,
        branch_score_variance_target_low=0.2,
        branch_score_variance_target_high=0.4,
        fitness_target_low=0.0,
        fitness_target_high=1.0,
        objective_weight_innovation=0.0,
        objective_weight_diversity=0.0,
        objective_weight_branch_variance=1.0,
        objective_weight_fitness=0.0,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(control_log),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    assert "avg_branch_score_variance" in payload["kpi"]
    assert payload["config"]["objective_weight_branch_variance"] == 1.0
    assert abs(float(payload["config"]["branch_ladder_jitter"]) - 0.004) < 1e-9
    assert abs(float(payload["config"]["branch_ladder_shape_jitter"]) - 0.006) < 1e-9
    assert abs(float(payload["config"]["branch_ladder_scale_min"]) - 0.9) < 1e-9
    assert abs(float(payload["config"]["branch_ladder_scale_max"]) - 1.1) < 1e-9
    assert payload["config"]["branch_score_variance_target_low"] == 0.2
    assert payload["config"]["branch_score_variance_target_high"] == 0.4

    rows = [json.loads(x) for x in control_log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 2
    assert "branch_variance" in rows[0]["objective_errors"]
    assert "branch_score_variance" in rows[0]
    assert abs(float(rows[0]["branch_explorer"]["ladder_jitter"]) - 0.004) < 1e-9
    assert abs(float(rows[0]["branch_explorer"]["ladder_shape_jitter"]) - 0.006) < 1e-9
    assert abs(float(rows[0]["branch_explorer"]["ladder_scale_min"]) - 0.9) < 1e-9
    assert abs(float(rows[0]["branch_explorer"]["ladder_scale_max"]) - 1.1) < 1e-9


def test_run_adaptive_civilization_v01_exploration_trigger_sets_temperature(
    tmp_path: Path, monkeypatch
) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        return {
            "kpi": {"best_selection_score": 0.8, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "speciation": {"species_count": 2},
            "observation_logs": {"innovation_event_count": 0},
        }

    captured_temps = []
    captured_sizes = []

    def _fake_branch_explorer(**kwargs):
        captured_temps.append(float(kwargs.get("selection_temperature", 0.0)))
        captured_sizes.append(int(kwargs.get("branch_ladder_size", 0)))
        return {
            "fork_count": 4,
            "ranking": {
                "winners": [
                    {"branch_state_id": "x1", "score": 0.8, "migration_rate": 0.20, "merge_rate": 0.10},
                    {"branch_state_id": "x2", "score": 0.2, "migration_rate": 0.00, "merge_rate": 0.30},
                ],
                "ranked": [
                    {"branch_state_id": "x1", "score": 0.8},
                    {"branch_state_id": "x2", "score": 0.2},
                ],
            },
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)
    monkeypatch.setattr(mod, "run_civilization_branch_explorer_v01", _fake_branch_explorer)

    payload = mod.run_adaptive_civilization_v01(
        cycles=3,
        generations=4,
        branch_explorer_enabled=True,
        branch_fork_count=4,
        branch_top_k=2,
        branch_ladder_size=7,
        branch_selection_temperature=0.0,
        exploration_trigger_enabled=True,
        exploration_trigger_zero_innovation_cycles=1,
        exploration_boost_cycles=1,
        exploration_selection_temperature=0.9,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(tmp_path / "control_event_log_v01.jsonl"),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    assert payload["config"]["exploration_trigger_enabled"] is True
    assert captured_temps == [0.9, 0.0, 0.0]
    assert captured_sizes == [7, 7, 7]
    assert payload["kpi"]["exploration_activation_count"] == 1
    assert abs(float(payload["kpi"]["exploration_activation_rate"]) - (1.0 / 3.0)) < 1e-6
    assert abs(float(payload["kpi"]["exploration_duration_avg"]) - 1.0) < 1e-9
    assert payload["kpi"]["exploration_duration_max"] == 1
    assert abs(float(payload["kpi"]["exploration_interval_avg"]) - 0.0) < 1e-9
    assert payload["kpi"]["exploration_interval_min"] == 0
    est = payload.get("exploration_stats", {})
    assert est.get("starts") == [1]
    assert est.get("durations") == [1]
    assert est.get("intervals") == []


def test_run_adaptive_civilization_v01_exploration_decay_temperature(
    tmp_path: Path, monkeypatch
) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        return {
            "kpi": {"best_selection_score": 0.8, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "speciation": {"species_count": 2},
            "observation_logs": {"innovation_event_count": 0},
        }

    captured_temps = []

    def _fake_branch_explorer(**kwargs):
        captured_temps.append(float(kwargs.get("selection_temperature", 0.0)))
        return {
            "fork_count": 3,
            "ranking": {
                "winners": [
                    {"branch_state_id": "x1", "score": 0.8, "migration_rate": 0.20, "merge_rate": 0.10},
                    {"branch_state_id": "x2", "score": 0.2, "migration_rate": 0.00, "merge_rate": 0.30},
                ],
                "ranked": [
                    {"branch_state_id": "x1", "score": 0.8},
                    {"branch_state_id": "x2", "score": 0.2},
                ],
            },
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)
    monkeypatch.setattr(mod, "run_civilization_branch_explorer_v01", _fake_branch_explorer)

    mod.run_adaptive_civilization_v01(
        cycles=3,
        generations=4,
        branch_explorer_enabled=True,
        branch_fork_count=3,
        branch_top_k=2,
        branch_selection_temperature=0.0,
        exploration_trigger_enabled=True,
        exploration_trigger_zero_innovation_cycles=1,
        exploration_boost_cycles=3,
        exploration_selection_temperature=0.9,
        exploration_decay_enabled=True,
        exploration_decay_factor=0.5,
        exploration_decay_min_temperature=0.3,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(tmp_path / "control_event_log_v01.jsonl"),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    # step0:0.9, step1:0.45, step2:0.225 -> clipped to min 0.3
    assert [round(x, 3) for x in captured_temps] == [0.9, 0.45, 0.3]


def test_run_adaptive_civilization_v01_exploration_cooldown_blocks_retrigger(
    tmp_path: Path, monkeypatch
) -> None:
    call = {"n": 0}

    def _fake_run_parallel_civilizations_v01(**kwargs):
        call["n"] += 1
        seq = [0, 1, 0, 0]  # innovation density toggles to create a second edge-crossing
        idx = min(call["n"] - 1, len(seq) - 1)
        return {
            "kpi": {"best_selection_score": 0.8, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "speciation": {"species_count": 2},
            "observation_logs": {"innovation_event_count": seq[idx]},
        }

    captured_temps = []

    def _fake_branch_explorer(**kwargs):
        captured_temps.append(float(kwargs.get("selection_temperature", 0.0)))
        return {
            "fork_count": 3,
            "ranking": {
                "winners": [
                    {"branch_state_id": "x1", "score": 0.8, "migration_rate": 0.20, "merge_rate": 0.10},
                    {"branch_state_id": "x2", "score": 0.2, "migration_rate": 0.00, "merge_rate": 0.30},
                ],
                "ranked": [
                    {"branch_state_id": "x1", "score": 0.8},
                    {"branch_state_id": "x2", "score": 0.2},
                ],
            },
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)
    monkeypatch.setattr(mod, "run_civilization_branch_explorer_v01", _fake_branch_explorer)

    payload = mod.run_adaptive_civilization_v01(
        cycles=4,
        generations=1,  # innovation_event_count maps directly to density
        branch_explorer_enabled=True,
        branch_fork_count=3,
        branch_top_k=2,
        branch_selection_temperature=0.0,
        exploration_trigger_enabled=True,
        exploration_trigger_zero_innovation_cycles=1,
        exploration_boost_cycles=1,
        exploration_cooldown_cycles=2,
        exploration_selection_temperature=0.9,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(tmp_path / "control_event_log_v01.jsonl"),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    # without cooldown this sequence could re-trigger; cooldown keeps only first burst active
    assert captured_temps == [0.9, 0.0, 0.0, 0.0]
    assert payload["kpi"]["exploration_activation_count"] == 1


def test_run_adaptive_civilization_v01_branch_variance_valid_excludes_skipped(
    tmp_path: Path, monkeypatch
) -> None:
    def _fake_run_parallel_civilizations_v01(**kwargs):
        return {
            "kpi": {"best_selection_score": 0.8, "civilization_count": 6},
            "generation_competition": [
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
                {"winner_civilization_id": "civ_01"},
            ],
            "speciation": {"species_count": 2},
            "observation_logs": {"innovation_event_count": 1},
        }

    def _fake_branch_explorer(**kwargs):
        return {
            "fork_count": 4,
            "evaluated_branch_count": 2,
            "timeout_reached": True,
            "ranking": {
                "winners": [
                    {"branch_state_id": "x1", "score": 0.7, "migration_rate": 0.2, "merge_rate": 0.1},
                    {"branch_state_id": "x2", "score": 0.3, "migration_rate": 0.1, "merge_rate": 0.2},
                ],
                "ranked": [
                    {"branch_state_id": "x1", "score": 0.7, "innovation_density": 0.2, "lineage_diversity": 0.3, "best_selection_score": 0.8},
                    {"branch_state_id": "x2", "score": 0.3, "innovation_density": 0.1, "lineage_diversity": 0.2, "best_selection_score": 0.6},
                    {"branch_state_id": "x3", "score": 0.0, "status": "timeout_skipped"},
                    {"branch_state_id": "x4", "score": 0.0, "status": "not_selected"},
                ],
            },
        }

    monkeypatch.setattr(mod, "run_parallel_civilizations_v01", _fake_run_parallel_civilizations_v01)
    monkeypatch.setattr(mod, "run_civilization_branch_explorer_v01", _fake_branch_explorer)

    payload = mod.run_adaptive_civilization_v01(
        cycles=1,
        generations=4,
        branch_explorer_enabled=True,
        branch_fork_count=4,
        branch_top_k=2,
        output_root_dir=str(tmp_path / "adaptive_runs"),
        control_event_log_jsonl=str(tmp_path / "control_event_log_v01.jsonl"),
        output_summary_json=str(tmp_path / "adaptive_civilization_summary_v01.json"),
    )

    row = payload["events"][0]
    be = row["branch_explorer"]
    assert be["branch_ranked_count"] == 4
    assert be["branch_executed_count"] == 2
    assert be["branch_skipped_count"] == 2
    # valid variance should use 0.7 and 0.3 only => variance 0.04
    assert abs(float(row["branch_score_variance_valid"]) - 0.04) < 1e-9
    assert "avg_branch_score_variance_valid" in payload["kpi"]
