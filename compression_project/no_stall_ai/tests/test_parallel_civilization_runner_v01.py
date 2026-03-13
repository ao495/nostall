from __future__ import annotations

import json
from pathlib import Path

import no_stall_ai.no_stall.civilization.parallel_civilization_runner_v01 as mod


def test_run_parallel_civilizations_v01_builds_summary_history_and_dashboard(
    tmp_path: Path, monkeypatch
) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)

        # Hypothesis validation and law candidate artifacts expected by runner aggregation.
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            "\n".join(
                [
                    json.dumps({"hypothesis_id": f"h{idx}_1", "status": "validated"}),
                    json.dumps({"hypothesis_id": f"h{idx}_2", "status": "testing"}),
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps({"law_candidates": [{"id": f"law_{idx}_1"}, {"id": f"law_{idx}_2"}]}, ensure_ascii=False),
            encoding="utf-8",
        )

        return {
            "version": "v0.1",
            "cycles_ran": 2,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"winner_{idx}",
            "cycles": [
                {
                    "winner_score": 0.5 + 0.1 * idx,
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": [f"b{idx}_1", f"b{idx}_2"],
                },
                {
                    "winner_score": 0.6 + 0.1 * idx,
                    "budget_exceeded": (idx % 2 == 0),
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": [f"b{idx}_1", f"b{idx}_2"],
                },
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    summary_path = tmp_path / "multi_civ_summary_v01.json"
    history_path = tmp_path / "multi_civ_history_v01.jsonl"
    dashboard_html = tmp_path / "parallel_civilizations_dashboard_v01.html"
    dashboard_json = tmp_path / "parallel_civilizations_dashboard_v01.json"

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=3,
        max_parallel=2,
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(summary_path),
        multi_civ_history_jsonl=str(history_path),
        dashboard_html=str(dashboard_html),
        dashboard_json=str(dashboard_json),
        max_cycles=2,
    )

    assert summary["kpi"]["civilization_count"] == 3
    assert "best_selection_score" in summary["kpi"]
    assert summary["selection"]["winner"] == summary["kpi"]["best_civilization"]
    assert summary_path.exists()
    assert history_path.exists()
    assert dashboard_html.exists()
    assert dashboard_json.exists()

    rows = [x for x in history_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 3
    first = json.loads(rows[0])
    assert "run_id" in first
    assert "civilization_id" in first
    assert "avg_winner_score" in first
    assert "selection_score" in first
    assert "selection_score_components" in first
    comps = first["selection_score_components"]["contrib"]
    total = (
        float(comps["score_contrib"])
        + float(comps["validated_contrib"])
        + float(comps["law_contrib"])
        + float(comps["tput_contrib"])
        + float(comps["breach_contrib"])
    )
    assert abs(total - float(first["selection_score_total"])) < 1e-6

    d_payload = json.loads(dashboard_json.read_text(encoding="utf-8"))
    assert d_payload["civilization_count"] == 3
    assert "kpi" in d_payload
    assert "civilizations" in d_payload
    assert "best_selection_score" in d_payload["kpi"]


def test_run_parallel_civilizations_v01_with_mutation_generations(
    tmp_path: Path, monkeypatch
) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps({"law_candidates": [{"id": f"law_{idx}"}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.6 + (idx % 3) * 0.05,
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=3,
        max_parallel=2,
        generations=2,
        mutation_enabled=True,
        mutation_rate=0.1,
        lineage_jsonl=str(tmp_path / "multi_civ_lineage_v01.jsonl"),
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
    )

    assert summary["config"]["generations"] == 2
    assert summary["config"]["mutation_enabled"] is True
    assert len(summary["civilizations"]) == 6
    assert call_index["n"] == 6


def test_run_parallel_civilizations_v01_sandbox_breaker_hook(tmp_path: Path, monkeypatch) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps({"law_candidates": [{"id": f"law_{idx}"}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.62 + (idx % 2) * 0.05,
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=3,
        max_parallel=2,
        generations=2,
        mutation_enabled=True,
        mutation_rate=0.1,
        lineage_jsonl=str(tmp_path / "multi_civ_lineage_v01.jsonl"),
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        sandbox_breaker_enabled=True,
        sandbox_breaker_config_path="",
        sandbox_breaker_seed=13,
        sandbox_breaker_post_switch_settling_cycles=2,
        sandbox_breaker_post_switch_destruction_scale=0.3,
        sandbox_breaker_post_switch_migration_scale=0.5,
        sandbox_breaker_post_switch_refinement_cycles=2,
        sandbox_breaker_post_switch_refinement_mutation_scale=0.5,
        sandbox_breaker_post_switch_refinement_branch_bonus=1,
        sandbox_breaker_post_switch_threshold_break_bias_cycles=2,
        sandbox_breaker_post_switch_threshold_break_score_bonus=0.2,
        sandbox_breaker_event_log_jsonl=str(tmp_path / "sandbox_breaker_event_log_v01.jsonl"),
    )

    assert summary["sandbox_breaker"]["enabled"] is True
    assert len(summary["sandbox_breaker"]["generations"]) == 2
    assert "exploration_entropy" in summary["sandbox_breaker"]["generations"][0]
    assert "sandbox_dominance" in summary["sandbox_breaker"]["generations"][0]
    assert "destruction_count_cycle" in summary["sandbox_breaker"]["generations"][0]
    assert "dominance_change" in summary["sandbox_breaker"]["generations"][0]
    assert "settling_window_active" in summary["sandbox_breaker"]["generations"][0]
    assert summary["config"]["sandbox_breaker_post_switch_settling_cycles"] == 2
    assert abs(float(summary["config"]["sandbox_breaker_post_switch_destruction_scale"]) - 0.3) < 1e-9
    assert abs(float(summary["config"]["sandbox_breaker_post_switch_migration_scale"]) - 0.5) < 1e-9
    assert summary["config"]["sandbox_breaker_post_switch_refinement_cycles"] == 2
    assert abs(float(summary["config"]["sandbox_breaker_post_switch_refinement_mutation_scale"]) - 0.5) < 1e-9
    assert summary["config"]["sandbox_breaker_post_switch_refinement_branch_bonus"] == 1
    assert summary["config"]["sandbox_breaker_post_switch_threshold_break_bias_cycles"] == 2
    assert abs(float(summary["config"]["sandbox_breaker_post_switch_threshold_break_score_bonus"]) - 0.2) < 1e-9
    assert "destruction_rate" in summary["sandbox_breaker"]
    assert "dominance_counts" in summary["sandbox_breaker"]
    assert "sandbox_dominance" in summary["sandbox_breaker"]
    assert any("sandbox_id" in row for row in summary["civilizations"])
    assert any("sandbox_role" in row for row in summary["civilizations"])
    assert any("selection_score_pre_sandbox" in row for row in summary["civilizations"])
    assert Path(summary["sandbox_breaker"]["sandbox_breaker_event_log_jsonl"]).exists()


def test_run_parallel_civilizations_v01_law_enabled_writes_policy_hints(
    tmp_path: Path, monkeypatch
) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps(
                {
                    "law_candidates": [
                        {
                            "id": f"law_{idx}",
                            "confidence": 0.80,
                            "condition": {"task_length": ">800"},
                            "action": {"action": "adjust_promotion_window"},
                        }
                    ]
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.7 + (idx % 3) * 0.01,
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=3,
        max_parallel=2,
        generations=2,
        mutation_enabled=True,
        mutation_rate=0.1,
        lineage_jsonl=str(tmp_path / "multi_civ_lineage_v01.jsonl"),
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        law_enabled=True,
        law_min_confidence=0.6,
        law_top_k=3,
        law_bias_strength=0.5,
    )

    assert summary["config"]["law_enabled"] is True
    assert summary["config"]["law_top_k"] == 3
    assert any(int(r.get("law_policy_hints_count", 0)) > 0 for r in summary["civilizations"])

    hints_path = Path(summary["selection"]["winner_knowledge"]["policy_hints_json"])
    assert hints_path.exists()
    payload = json.loads(hints_path.read_text(encoding="utf-8"))
    assert payload["count"] >= 1
    assert isinstance(payload.get("policy_hints"), list)


def test_run_parallel_civilizations_v01_mini_candidates_enqueue_shadow_queue(
    tmp_path: Path, monkeypatch
) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps(
                {
                    "law_candidates": [
                        {
                            "id": f"law_{idx}",
                            "confidence": 0.80,
                            "condition": {"task_length": ">800"},
                            "action": {"action": "adjust_promotion_window"},
                        }
                    ]
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.7 + (idx % 3) * 0.02,
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    mini_candidates_json = tmp_path / "mini_candidates_v01.json"
    mini_generated_dir = tmp_path / "generated"
    mini_shadow_queue_jsonl = tmp_path / "mini_shadow_queue_v01.jsonl"
    law_influence_json = tmp_path / "law_influence_dashboard_v01.json"
    law_influence_html = tmp_path / "law_influence_dashboard_v01.html"

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=3,
        max_parallel=2,
        generations=2,
        mutation_enabled=True,
        mutation_rate=0.1,
        lineage_jsonl=str(tmp_path / "multi_civ_lineage_v01.jsonl"),
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        law_enabled=True,
        mini_candidate_enabled=True,
        mini_candidate_top_k=5,
        mini_candidate_min_effect_size=-1.0,
        mini_candidate_min_support=1,
        mini_candidates_json=str(mini_candidates_json),
        mini_generated_dir=str(mini_generated_dir),
        mini_shadow_queue_jsonl=str(mini_shadow_queue_jsonl),
        law_influence_html=str(law_influence_html),
        law_influence_json=str(law_influence_json),
    )

    assert "mini_candidates" in summary
    assert summary["mini_candidates"]["count"] >= 1
    assert mini_candidates_json.exists()
    assert mini_shadow_queue_jsonl.exists()
    assert law_influence_json.exists()
    assert law_influence_html.exists()

    queue_rows = [x for x in mini_shadow_queue_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(queue_rows) >= 1
    first = json.loads(queue_rows[0])
    assert first["status"] == "pending"
    assert first["source"] == "law_to_mini_v01"
    assert "mini_id" in first


def test_run_parallel_civilizations_v01_law_evolution_outputs(tmp_path: Path, monkeypatch) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps(
                {
                    "law_candidates": [
                        {
                            "id": f"law_{idx}",
                            "confidence": 0.85,
                            "condition": {"task_length": ">800"},
                            "action": {"action": "adjust_promotion_window", "delta_strategy_weight": 0.05},
                        }
                    ]
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.72 + (idx % 3) * 0.03,
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    law_ranking_json = tmp_path / "law_ranking_v01.json"
    law_mutations_json = tmp_path / "law_mutations_v01.json"
    law_retired_json = tmp_path / "law_retired_v01.json"
    law_influence_json = tmp_path / "law_influence_dashboard_v01.json"
    law_cross_civ_eval_json = tmp_path / "law_cross_civ_eval_v01.json"
    law_family_leaderboard_json = tmp_path / "law_family_leaderboard_v01.json"
    law_family_leaderboard_html = tmp_path / "law_family_leaderboard_v01.html"
    law_family_environment_heatmap_json = tmp_path / "law_family_environment_heatmap_v01.json"
    law_family_environment_heatmap_html = tmp_path / "law_family_environment_heatmap_v01.html"

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=3,
        max_parallel=2,
        generations=1,
        mutation_enabled=False,
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        law_enabled=True,
        law_evolution_enabled=True,
        law_influence_json=str(law_influence_json),
        law_ranking_json=str(law_ranking_json),
        law_mutations_json=str(law_mutations_json),
        law_retired_json=str(law_retired_json),
        law_cross_civ_eval_json=str(law_cross_civ_eval_json),
        law_family_leaderboard_json=str(law_family_leaderboard_json),
        law_family_leaderboard_html=str(law_family_leaderboard_html),
        law_family_environment_heatmap_json=str(law_family_environment_heatmap_json),
        law_family_environment_heatmap_html=str(law_family_environment_heatmap_html),
    )

    assert "law_evolution" in summary
    assert summary["law_evolution"]["ranking_count"] >= 1
    assert "generation_competition" in summary
    assert len(summary["generation_competition"]) == 1
    assert "law_cross_civ_eval" in summary
    assert "law_family_leaderboard" in summary
    assert "law_family_environment_heatmap" in summary
    assert law_influence_json.exists()
    assert law_ranking_json.exists()
    assert law_mutations_json.exists()
    assert law_retired_json.exists()
    assert law_cross_civ_eval_json.exists()
    assert law_family_leaderboard_json.exists()
    assert law_family_leaderboard_html.exists()
    assert law_family_environment_heatmap_json.exists()
    assert law_family_environment_heatmap_html.exists()


def test_run_parallel_civilizations_v01_speciation_outputs(tmp_path: Path, monkeypatch) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps({"law_candidates": [{"id": f"law_{idx}", "confidence": 0.7}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.5 + (idx * 0.05),
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=4,
        max_parallel=2,
        generations=1,
        mutation_enabled=False,
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        speciation_enabled=True,
        species_count=2,
    )

    assert summary["speciation"]["enabled"] is True
    assert summary["speciation"]["species_count"] == 2
    assert len(summary["speciation"]["species"]) == 2
    assert all("species_id" in r for r in summary["civilizations"])


def test_run_parallel_civilizations_v01_merge_outputs(tmp_path: Path, monkeypatch) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps({"law_candidates": [{"id": f"law_{idx}", "confidence": 0.7}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.5 + (idx * 0.03),
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=4,
        max_parallel=2,
        generations=2,
        mutation_enabled=True,
        mutation_rate=0.1,
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        speciation_enabled=True,
        species_count=2,
        merge_enabled=True,
        merge_rate=0.5,
        max_merge_offspring=1,
    )

    assert summary["merge"]["enabled"] is True
    assert summary["config"]["merge_enabled"] is True
    assert len(summary["merge"]["generations"]) >= 1
    assert any(str(r.get("mutation_tag", "")) == "merge" for r in summary["civilizations"])


def test_run_parallel_civilizations_v01_environment_variation_outputs(tmp_path: Path, monkeypatch) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps({"law_candidates": [{"id": f"law_{idx}", "confidence": 0.7}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.6 + (idx * 0.02),
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=3,
        max_parallel=2,
        generations=1,
        mutation_enabled=False,
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        environment_variation_enabled=True,
        environment_profiles="reasoning_heavy,exploration_heavy,generalization_heavy",
    )

    assert summary["environment_variation"]["enabled"] is True
    assert summary["environment_variation"]["environment_count"] == 3
    assert len(summary["environment_variation"]["environments"]) == 3
    assert all("environment_profile" in r for r in summary["civilizations"])


def test_run_parallel_civilizations_v01_migration_outputs(tmp_path: Path, monkeypatch) -> None:
    call_index = {"n": 0}

    def _fake_run_continuous_scheduler_v01(**kwargs) -> dict:
        call_index["n"] += 1
        idx = call_index["n"]
        run_dir = Path(str(kwargs["output_json"])).parent
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "hypothesis_validations_v01.jsonl").write_text(
            json.dumps({"hypothesis_id": f"h{idx}", "status": "validated"}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (run_dir / "law_candidates_from_hypothesis_v01.json").write_text(
            json.dumps({"law_candidates": [{"id": f"law_{idx}", "confidence": 0.7}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        return {
            "cycles_ran": 1,
            "stop_reason": "max_cycles_reached",
            "last_winner": f"w_{idx}",
            "cycles": [
                {
                    "winner_score": 0.6 + (idx * 0.01),
                    "budget_exceeded": False,
                    "cycle_elapsed_sec": 0.5,
                    "run_branches": ["a", "b"],
                }
            ],
        }

    monkeypatch.setattr(mod, "run_continuous_scheduler_v01", _fake_run_continuous_scheduler_v01)

    lineage_event_log = tmp_path / "lineage_event_log_v01.jsonl"
    fitness_window_log = tmp_path / "fitness_window_log_v01.jsonl"
    ecosystem_flow_log = tmp_path / "ecosystem_flow_log_v01.jsonl"
    innovation_event_log = tmp_path / "innovation_event_log_v01.jsonl"

    summary = mod.run_parallel_civilizations_v01(
        civilization_count=6,
        max_parallel=3,
        generations=2,
        mutation_enabled=True,
        mutation_rate=0.1,
        base_output_dir=str(tmp_path / "parallel_runs_v01"),
        multi_civ_summary_json=str(tmp_path / "multi_civ_summary_v01.json"),
        multi_civ_history_jsonl=str(tmp_path / "multi_civ_history_v01.jsonl"),
        dashboard_html=str(tmp_path / "parallel_civilizations_dashboard_v01.html"),
        dashboard_json=str(tmp_path / "parallel_civilizations_dashboard_v01.json"),
        max_cycles=1,
        environment_variation_enabled=True,
        environment_profiles="reasoning_heavy,exploration_heavy,generalization_heavy",
        migration_enabled=True,
        migration_rate=0.2,
        max_migration_offspring=2,
        lineage_event_log_jsonl=str(lineage_event_log),
        fitness_window_log_jsonl=str(fitness_window_log),
        ecosystem_flow_log_jsonl=str(ecosystem_flow_log),
        innovation_event_log_jsonl=str(innovation_event_log),
        innovation_fitness_jump_threshold=-1.0,
    )

    assert summary["migration"]["enabled"] is True
    assert summary["config"]["migration_enabled"] is True
    assert len(summary["migration"]["generations"]) >= 1
    assert "migration_success_rate" in summary["kpi"]
    assert any(str(r.get("mutation_tag", "")) == "migration" for r in summary["civilizations"])
    assert any(isinstance(g.get("flows", []), list) for g in summary["migration"]["generations"])
    assert "observation_logs" in summary
    assert summary["observation_logs"]["lineage_event_count"] > 0
    assert summary["observation_logs"]["fitness_window_count"] > 0
    assert summary["observation_logs"]["ecosystem_flow_count"] >= 0
    assert summary["observation_logs"]["innovation_event_count"] > 0
    assert lineage_event_log.exists()
    assert fitness_window_log.exists()
    assert ecosystem_flow_log.exists()
    assert innovation_event_log.exists()
