from __future__ import annotations

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_register_script_contains_structure_autotune_tasks() -> None:
    script = REPO_ROOT / "no_stall" / "research" / "register_nostall_tasks.ps1"
    text = script.read_text(encoding="utf-8")

    assert "NoStall_StructureAutotune" in text
    assert "run_structure_weight_analysis_pipeline.ps1" in text
    assert "NoStall_StructureAutotuneApply" in text
    assert "run_structure_weight_autotune_pipeline.ps1" in text
    assert "NoStall_ReasonerDailyReport" in text
    assert "run_reasoner_daily_report_pipeline.ps1" in text
    assert "NoStall_RuleCandidateReport" in text
    assert "run_rule_candidate_pipeline.ps1" in text
    assert "NoStall_RuleEvolution" in text
    assert "run_rule_evolution_pipeline.ps1" in text
    assert "NoStall_MapViewer" in text
    assert "run_map_viewer_pipeline.ps1" in text


def test_structure_autotune_pipeline_scripts_exist() -> None:
    analysis = REPO_ROOT / "no_stall" / "research" / "run_structure_weight_analysis_pipeline.ps1"
    apply = REPO_ROOT / "no_stall" / "research" / "run_structure_weight_autotune_pipeline.ps1"

    assert analysis.exists()
    assert apply.exists()

    analysis_text = analysis.read_text(encoding="utf-8")
    apply_text = apply.read_text(encoding="utf-8")

    assert "structure_weight_analysis" in analysis_text
    assert "build_structure_strategy_dashboard" in analysis_text
    assert "build_research_center" in analysis_text

    assert "structure_weight_autotune" in apply_text
    assert "--apply" in apply_text
    assert "build_structure_strategy_dashboard" in apply_text


def test_reasoner_daily_pipeline_script_exists() -> None:
    pipeline = REPO_ROOT / "no_stall" / "research" / "run_reasoner_daily_report_pipeline.ps1"
    assert pipeline.exists()
    text = pipeline.read_text(encoding="utf-8")
    assert "build_reasoner_daily_report.py" in text
    assert "build_research_center.py" in text


def test_rule_candidate_pipeline_script_exists() -> None:
    pipeline = REPO_ROOT / "no_stall" / "research" / "run_rule_candidate_pipeline.ps1"
    assert pipeline.exists()
    text = pipeline.read_text(encoding="utf-8")
    assert "build_rule_candidate_report.py" in text
    assert "build_research_center.py" in text


def test_rule_evolution_pipeline_script_exists() -> None:
    pipeline = REPO_ROOT / "no_stall" / "research" / "run_rule_evolution_pipeline.ps1"
    assert pipeline.exists()
    text = pipeline.read_text(encoding="utf-8")
    assert "build_rule_candidate_report.py" in text
    assert "build_rule_evolution_monitor.py" in text
    assert "reasoner_daily_report.json" in text
    assert "build_research_center.py" in text


def test_map_viewer_pipeline_script_exists() -> None:
    pipeline = REPO_ROOT / "no_stall" / "research" / "run_map_viewer_pipeline.ps1"
    assert pipeline.exists()
    text = pipeline.read_text(encoding="utf-8")
    assert "build_map_viewer.py" in text
    assert "--map-viewer-dashboard" in text
    assert "build_research_center.py" in text
