"""Build unified Research Center page for all research dashboards."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict


def _file_meta(path: Path) -> Dict[str, str]:
    if not path.exists():
        return {"exists": "false", "mtime_utc": ""}
    mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
    return {"exists": "true", "mtime_utc": mtime}


def render_html(
    api_rel: str,
    math_rel: str,
    behavior_rel: str,
    correlation_rel: str,
    persona_rel: str,
    concept_rel: str,
    causal_adoption_rel: str,
    hyper_rel: str,
    lifecycle_rel: str,
    evolution_tree_rel: str,
    health_rel: str,
    anomaly_rel: str,
    stabilizer_rel: str,
    daily_report_rel: str,
    reasoner_rel: str,
    rule_candidate_rel: str,
    rule_evolution_rel: str,
    map_viewer_rel: str,
    civilization_dashboard_rel: str,
    attractor_dashboard_rel: str,
    zero_api_dashboard_rel: str,
    mini_role_impact_dashboard_rel: str,
    kernel_revision_dashboard_rel: str,
    kernel_longitudinal_dashboard_rel: str,
    scheduler_dashboard_rel: str,
    parallel_mini_reinforcement_rel: str,
    civilization_policy_rel: str,
    civilization_correction_rel: str,
    civilization_evolution_rel: str,
    civilization_meta_policy_rel: str,
    civilization_knowledge_evolution_rel: str,
    insight_rel: str,
    insight_law_strength_rel: str,
    insight_law_drift_rel: str,
    concept_starmap_rel: str,
    insight_priority_rel: str,
    insight_injection_rel: str,
    insight_flow_rel: str,
    insight_steering_rel: str,
    structure_strategy_rel: str,
    step_learning_rel: str,
    civilization_index_rel: str,
    civilization_stabilizer_rel: str,
    civilization_lattice_rel: str,
    civilization_forecast_rel: str,
    civilization_navigation_rel: str,
    civilization_actuator_rel: str,
    civilization_autodrive_rel: str,
    civilization_judge_rel: str,
    civilization_metasupervisor_rel: str,
    civilization_metapolicy_rel: str,
    civilization_policy_orchestrator_rel: str,
    civilization_alignment_kernel_rel: str,
    civilization_meta_causality_rel: str,
    civilization_causal_decision_rel: str,
    civilization_multiagent_rel: str,
    civilization_autoexecutor_rel: str,
    civilization_autofeedback_rel: str,
    civilization_adaptive_loop_rel: str,
    civilization_structural_intelligence_rel: str,
    civilization_structural_evolution_rel: str,
    civilization_structural_coherence_rel: str,
    civilization_structural_field_rel: str,
    civilization_behavioral_dynamics_rel: str,
    civilization_behavior_evolution_feedback_rel: str,
    civilization_mini_adapter_rel: str,
    civilization_mini_darwin_multifeedback_rel: str,
    parallel_civilizations_rel: str,
    civilization_diversity_coherence_rel: str,
    civilization_external_constraints_rel: str,
    civilization_internal_adaptation_rel: str,
    civilization_mini_darwin_adaptive_rel: str,
    civilization_multi_environment_rel: str,
    civilization_environment_branching_rel: str,
    civilization_environment_evolution_rel: str,
    civilization_environment_speciation_rel: str,
    civilization_clade_adaptation_rel: str,
    civilization_clade_specialization_rel: str,
    civilization_clade_interaction_rel: str,
    civilization_clade_interaction_evolution_rel: str,
    civilization_co_evolution_rel: str,
    civilization_co_evolution_field_rel: str,
    civilization_field_consolidation_rel: str,
    civilization_tri_overlayer_integration_rel: str,
    api_meta: Dict[str, str],
    math_meta: Dict[str, str],
    behavior_meta: Dict[str, str],
    correlation_meta: Dict[str, str],
    persona_meta: Dict[str, str],
    concept_meta: Dict[str, str],
    causal_adoption_meta: Dict[str, str],
    hyper_meta: Dict[str, str],
    lifecycle_meta: Dict[str, str],
    evolution_tree_meta: Dict[str, str],
    health_meta: Dict[str, str],
    anomaly_meta: Dict[str, str],
    stabilizer_meta: Dict[str, str],
    daily_report_meta: Dict[str, str],
    reasoner_meta: Dict[str, str],
    rule_candidate_meta: Dict[str, str],
    rule_evolution_meta: Dict[str, str],
    map_viewer_meta: Dict[str, str],
    civilization_dashboard_meta: Dict[str, str],
    attractor_dashboard_meta: Dict[str, str],
    zero_api_dashboard_meta: Dict[str, str],
    mini_role_impact_dashboard_meta: Dict[str, str],
    kernel_revision_dashboard_meta: Dict[str, str],
    kernel_longitudinal_dashboard_meta: Dict[str, str],
    scheduler_dashboard_meta: Dict[str, str],
    parallel_mini_reinforcement_meta: Dict[str, str],
    civilization_policy_meta: Dict[str, str],
    civilization_correction_meta: Dict[str, str],
    civilization_evolution_meta: Dict[str, str],
    civilization_meta_policy_meta: Dict[str, str],
    civilization_knowledge_evolution_meta: Dict[str, str],
    insight_meta: Dict[str, str],
    insight_law_strength_meta: Dict[str, str],
    insight_law_drift_meta: Dict[str, str],
    concept_starmap_meta: Dict[str, str],
    insight_priority_meta: Dict[str, str],
    insight_injection_meta: Dict[str, str],
    insight_flow_meta: Dict[str, str],
    insight_steering_meta: Dict[str, str],
    structure_strategy_meta: Dict[str, str],
    step_learning_meta: Dict[str, str],
    civilization_index_meta: Dict[str, str],
    civilization_stabilizer_meta: Dict[str, str],
    civilization_lattice_meta: Dict[str, str],
    civilization_forecast_meta: Dict[str, str],
    civilization_navigation_meta: Dict[str, str],
    civilization_actuator_meta: Dict[str, str],
    civilization_autodrive_meta: Dict[str, str],
    civilization_judge_meta: Dict[str, str],
    civilization_metasupervisor_meta: Dict[str, str],
    civilization_metapolicy_meta: Dict[str, str],
    civilization_policy_orchestrator_meta: Dict[str, str],
    civilization_alignment_kernel_meta: Dict[str, str],
    civilization_meta_causality_meta: Dict[str, str],
    civilization_causal_decision_meta: Dict[str, str],
    civilization_multiagent_meta: Dict[str, str],
    civilization_autoexecutor_meta: Dict[str, str],
    civilization_autofeedback_meta: Dict[str, str],
    civilization_adaptive_loop_meta: Dict[str, str],
    civilization_structural_intelligence_meta: Dict[str, str],
    civilization_structural_evolution_meta: Dict[str, str],
    civilization_structural_coherence_meta: Dict[str, str],
    civilization_structural_field_meta: Dict[str, str],
    civilization_behavioral_dynamics_meta: Dict[str, str],
    civilization_behavior_evolution_feedback_meta: Dict[str, str],
    civilization_mini_adapter_meta: Dict[str, str],
    civilization_mini_darwin_multifeedback_meta: Dict[str, str],
    parallel_civilizations_meta: Dict[str, str],
    civilization_diversity_coherence_meta: Dict[str, str],
    civilization_external_constraints_meta: Dict[str, str],
    civilization_internal_adaptation_meta: Dict[str, str],
    civilization_mini_darwin_adaptive_meta: Dict[str, str],
    civilization_multi_environment_meta: Dict[str, str],
    civilization_environment_branching_meta: Dict[str, str],
    civilization_environment_evolution_meta: Dict[str, str],
    civilization_environment_speciation_meta: Dict[str, str],
    civilization_clade_adaptation_meta: Dict[str, str],
    civilization_clade_specialization_meta: Dict[str, str],
    civilization_clade_interaction_meta: Dict[str, str],
    civilization_clade_interaction_evolution_meta: Dict[str, str],
    civilization_co_evolution_meta: Dict[str, str],
    civilization_co_evolution_field_meta: Dict[str, str],
    civilization_field_consolidation_meta: Dict[str, str],
    civilization_tri_overlayer_integration_meta: Dict[str, str],
) -> str:
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Research Center</title>
  <style>
    :root {{
      --bg: #f5f6f8;
      --ink: #1d2128;
      --card: #ffffff;
      --line: #d8dce4;
      --accent: #1f5b8f;
    }}
    body {{
      margin: 0;
      background: linear-gradient(180deg, #eef3fb 0%, var(--bg) 45%);
      color: var(--ink);
      font-family: "Segoe UI", "Yu Gothic UI", sans-serif;
    }}
    .wrap {{
      max-width: 1400px;
      margin: 20px auto;
      padding: 0 16px 20px;
    }}
    .head {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 10px;
    }}
    .meta {{
      font-size: 12px;
      color: #4b5563;
    }}
    .tabs {{
      display: flex;
      gap: 8px;
      margin: 10px 0;
    }}
    .tabbtn {{
      border: 1px solid var(--line);
      background: var(--card);
      color: var(--ink);
      border-radius: 8px;
      padding: 8px 12px;
      cursor: pointer;
      font-weight: 600;
    }}
    .tabbtn.active {{
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
    }}
    .panel {{
      display: none;
      border: 1px solid var(--line);
      border-radius: 12px;
      overflow: hidden;
      background: #fff;
      min-height: 760px;
    }}
    .panel.active {{
      display: block;
    }}
    iframe {{
      width: 100%;
      height: 760px;
      border: 0;
      display: block;
      background: #fff;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="head">
      <h2>NoStall Research Center</h2>
      <div class="meta">API dashboard: exists={api_meta["exists"]}, updated_utc={api_meta["mtime_utc"]}</div>
      <div class="meta">Math dashboard: exists={math_meta["exists"]}, updated_utc={math_meta["mtime_utc"]}</div>
      <div class="meta">Behavior dashboard: exists={behavior_meta["exists"]}, updated_utc={behavior_meta["mtime_utc"]}</div>
      <div class="meta">Correlation dashboard: exists={correlation_meta["exists"]}, updated_utc={correlation_meta["mtime_utc"]}</div>
      <div class="meta">Persona dashboard: exists={persona_meta["exists"]}, updated_utc={persona_meta["mtime_utc"]}</div>
      <div class="meta">Concept dashboard: exists={concept_meta["exists"]}, updated_utc={concept_meta["mtime_utc"]}</div>
      <div class="meta">Causal Adoption dashboard: exists={causal_adoption_meta["exists"]}, updated_utc={causal_adoption_meta["mtime_utc"]}</div>
      <div class="meta">Hyper dashboard: exists={hyper_meta["exists"]}, updated_utc={hyper_meta["mtime_utc"]}</div>
      <div class="meta">Law Lifecycle dashboard: exists={lifecycle_meta["exists"]}, updated_utc={lifecycle_meta["mtime_utc"]}</div>
      <div class="meta">Evolution Tree dashboard: exists={evolution_tree_meta["exists"]}, updated_utc={evolution_tree_meta["mtime_utc"]}</div>
      <div class="meta">Health dashboard: exists={health_meta["exists"]}, updated_utc={health_meta["mtime_utc"]}</div>
      <div class="meta">Anomaly dashboard: exists={anomaly_meta["exists"]}, updated_utc={anomaly_meta["mtime_utc"]}</div>
      <div class="meta">Stabilizer dashboard: exists={stabilizer_meta["exists"]}, updated_utc={stabilizer_meta["mtime_utc"]}</div>
      <div class="meta">Daily report: exists={daily_report_meta["exists"]}, updated_utc={daily_report_meta["mtime_utc"]}</div>
      <div class="meta">Reasoner metrics: exists={reasoner_meta["exists"]}, updated_utc={reasoner_meta["mtime_utc"]}</div>
      <div class="meta">Rule candidates: exists={rule_candidate_meta["exists"]}, updated_utc={rule_candidate_meta["mtime_utc"]}</div>
      <div class="meta">Rule evolution: exists={rule_evolution_meta["exists"]}, updated_utc={rule_evolution_meta["mtime_utc"]}</div>
      <div class="meta">Map viewer: exists={map_viewer_meta["exists"]}, updated_utc={map_viewer_meta["mtime_utc"]}</div>
      <div class="meta">Civilization dashboard: exists={civilization_dashboard_meta["exists"]}, updated_utc={civilization_dashboard_meta["mtime_utc"]}</div>
      <div class="meta">Attractor dashboard: exists={attractor_dashboard_meta["exists"]}, updated_utc={attractor_dashboard_meta["mtime_utc"]}</div>
      <div class="meta">Zero-API dashboard: exists={zero_api_dashboard_meta["exists"]}, updated_utc={zero_api_dashboard_meta["mtime_utc"]}</div>
      <div class="meta">Mini Role Impact dashboard: exists={mini_role_impact_dashboard_meta["exists"]}, updated_utc={mini_role_impact_dashboard_meta["mtime_utc"]}</div>
      <div class="meta">Kernel Revision dashboard: exists={kernel_revision_dashboard_meta["exists"]}, updated_utc={kernel_revision_dashboard_meta["mtime_utc"]}</div>
      <div class="meta">Kernel Evolution dashboard: exists={kernel_longitudinal_dashboard_meta["exists"]}, updated_utc={kernel_longitudinal_dashboard_meta["mtime_utc"]}</div>
      <div class="meta">Scheduler OS dashboard: exists={scheduler_dashboard_meta["exists"]}, updated_utc={scheduler_dashboard_meta["mtime_utc"]}</div>
      <div class="meta">Parallel Mini Reinforcement dashboard: exists={parallel_mini_reinforcement_meta["exists"]}, updated_utc={parallel_mini_reinforcement_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Policy dashboard: exists={civilization_policy_meta["exists"]}, updated_utc={civilization_policy_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Correction dashboard: exists={civilization_correction_meta["exists"]}, updated_utc={civilization_correction_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Evolution dashboard: exists={civilization_evolution_meta["exists"]}, updated_utc={civilization_evolution_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Meta-Policy dashboard: exists={civilization_meta_policy_meta["exists"]}, updated_utc={civilization_meta_policy_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Knowledge-Evolution dashboard: exists={civilization_knowledge_evolution_meta["exists"]}, updated_utc={civilization_knowledge_evolution_meta["mtime_utc"]}</div>
      <div class="meta">Insight dashboard: exists={insight_meta["exists"]}, updated_utc={insight_meta["mtime_utc"]}</div>
      <div class="meta">Insight law strength: exists={insight_law_strength_meta["exists"]}, updated_utc={insight_law_strength_meta["mtime_utc"]}</div>
      <div class="meta">Insight law drift: exists={insight_law_drift_meta["exists"]}, updated_utc={insight_law_drift_meta["mtime_utc"]}</div>
      <div class="meta">Concept StarMap: exists={concept_starmap_meta["exists"]}, updated_utc={concept_starmap_meta["mtime_utc"]}</div>
      <div class="meta">Insight Priority: exists={insight_priority_meta["exists"]}, updated_utc={insight_priority_meta["mtime_utc"]}</div>
      <div class="meta">Insight Injection: exists={insight_injection_meta["exists"]}, updated_utc={insight_injection_meta["mtime_utc"]}</div>
      <div class="meta">Insight Flow: exists={insight_flow_meta["exists"]}, updated_utc={insight_flow_meta["mtime_utc"]}</div>
      <div class="meta">Insight Steering: exists={insight_steering_meta["exists"]}, updated_utc={insight_steering_meta["mtime_utc"]}</div>
      <div class="meta">Structure Strategy: exists={structure_strategy_meta["exists"]}, updated_utc={structure_strategy_meta["mtime_utc"]}</div>
      <div class="meta">Step Learning: exists={step_learning_meta["exists"]}, updated_utc={step_learning_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Index: exists={civilization_index_meta["exists"]}, updated_utc={civilization_index_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Auto-Stabilizer: exists={civilization_stabilizer_meta["exists"]}, updated_utc={civilization_stabilizer_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Lattice: exists={civilization_lattice_meta["exists"]}, updated_utc={civilization_lattice_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Forecast: exists={civilization_forecast_meta["exists"]}, updated_utc={civilization_forecast_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Navigation: exists={civilization_navigation_meta["exists"]}, updated_utc={civilization_navigation_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Actuator: exists={civilization_actuator_meta["exists"]}, updated_utc={civilization_actuator_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Auto-Drive: exists={civilization_autodrive_meta["exists"]}, updated_utc={civilization_autodrive_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Judge: exists={civilization_judge_meta["exists"]}, updated_utc={civilization_judge_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Meta-Supervisor: exists={civilization_metasupervisor_meta["exists"]}, updated_utc={civilization_metasupervisor_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Meta-Policy: exists={civilization_metapolicy_meta["exists"]}, updated_utc={civilization_metapolicy_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Policy-Orchestrator: exists={civilization_policy_orchestrator_meta["exists"]}, updated_utc={civilization_policy_orchestrator_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Alignment Kernel: exists={civilization_alignment_kernel_meta["exists"]}, updated_utc={civilization_alignment_kernel_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Meta-Causality: exists={civilization_meta_causality_meta["exists"]}, updated_utc={civilization_meta_causality_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Causal-Decision: exists={civilization_causal_decision_meta["exists"]}, updated_utc={civilization_causal_decision_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Multi-Agent: exists={civilization_multiagent_meta["exists"]}, updated_utc={civilization_multiagent_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Auto-Executor: exists={civilization_autoexecutor_meta["exists"]}, updated_utc={civilization_autoexecutor_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Auto-Feedback: exists={civilization_autofeedback_meta["exists"]}, updated_utc={civilization_autofeedback_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Adaptive-Loop: exists={civilization_adaptive_loop_meta["exists"]}, updated_utc={civilization_adaptive_loop_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Structural-Intelligence: exists={civilization_structural_intelligence_meta["exists"]}, updated_utc={civilization_structural_intelligence_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Structural-Evolution: exists={civilization_structural_evolution_meta["exists"]}, updated_utc={civilization_structural_evolution_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Structural-Coherence: exists={civilization_structural_coherence_meta["exists"]}, updated_utc={civilization_structural_coherence_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Structural-Field: exists={civilization_structural_field_meta["exists"]}, updated_utc={civilization_structural_field_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Behavioral-Dynamics: exists={civilization_behavioral_dynamics_meta["exists"]}, updated_utc={civilization_behavioral_dynamics_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Behavior-Evolution Feedback: exists={civilization_behavior_evolution_feedback_meta["exists"]}, updated_utc={civilization_behavior_evolution_feedback_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Mini Adapter: exists={civilization_mini_adapter_meta["exists"]}, updated_utc={civilization_mini_adapter_meta["mtime_utc"]}</div>
      <div class="meta">Civilization ⇆ Mini ⇆ Darwin: exists={civilization_mini_darwin_multifeedback_meta["exists"]}, updated_utc={civilization_mini_darwin_multifeedback_meta["mtime_utc"]}</div>
      <div class="meta">Parallel Civilizations: exists={parallel_civilizations_meta["exists"]}, updated_utc={parallel_civilizations_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Diversity & Coherence: exists={civilization_diversity_coherence_meta["exists"]}, updated_utc={civilization_diversity_coherence_meta["mtime_utc"]}</div>
      <div class="meta">Civilization External Constraints: exists={civilization_external_constraints_meta["exists"]}, updated_utc={civilization_external_constraints_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Internal Adaptation: exists={civilization_internal_adaptation_meta["exists"]}, updated_utc={civilization_internal_adaptation_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Mini/Darwin Adaptive Evolution: exists={civilization_mini_darwin_adaptive_meta["exists"]}, updated_utc={civilization_mini_darwin_adaptive_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Multi-Environment Simulation: exists={civilization_multi_environment_meta["exists"]}, updated_utc={civilization_multi_environment_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Environment Branching: exists={civilization_environment_branching_meta["exists"]}, updated_utc={civilization_environment_branching_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Environment Evolution: exists={civilization_environment_evolution_meta["exists"]}, updated_utc={civilization_environment_evolution_meta["mtime_utc"]}</div>
      <div class="meta">Civilization Environment Speciation: exists={civilization_environment_speciation_meta["exists"]}, updated_utc={civilization_environment_speciation_meta["mtime_utc"]}</div>
      <div class="meta">Clade-Level Civilization Adaptation: exists={civilization_clade_adaptation_meta["exists"]}, updated_utc={civilization_clade_adaptation_meta["mtime_utc"]}</div>
      <div class="meta">Clade Specialization: exists={civilization_clade_specialization_meta["exists"]}, updated_utc={civilization_clade_specialization_meta["mtime_utc"]}</div>
      <div class="meta">Clade Interaction: exists={civilization_clade_interaction_meta["exists"]}, updated_utc={civilization_clade_interaction_meta["mtime_utc"]}</div>
      <div class="meta">Clade Interaction -> Evolution: exists={civilization_clade_interaction_evolution_meta["exists"]}, updated_utc={civilization_clade_interaction_evolution_meta["mtime_utc"]}</div>
      <div class="meta">Co-Evolution: exists={civilization_co_evolution_meta["exists"]}, updated_utc={civilization_co_evolution_meta["mtime_utc"]}</div>
      <div class="meta">Co-Evolution Field: exists={civilization_co_evolution_field_meta["exists"]}, updated_utc={civilization_co_evolution_field_meta["mtime_utc"]}</div>
      <div class="meta">Field Consolidation: exists={civilization_field_consolidation_meta["exists"]}, updated_utc={civilization_field_consolidation_meta["mtime_utc"]}</div>
      <div class="meta">Tri-Layer Overlayer Integration: exists={civilization_tri_overlayer_integration_meta["exists"]}, updated_utc={civilization_tri_overlayer_integration_meta["mtime_utc"]}</div>
    </div>
    <div class="tabs">
      <button class="tabbtn active" data-target="api_panel">API Law</button>
      <button class="tabbtn" data-target="math_panel">Mini Math</button>
      <button class="tabbtn" data-target="behavior_panel">Mini Behavior</button>
      <button class="tabbtn" data-target="correlation_panel">Correlation</button>
      <button class="tabbtn" data-target="persona_panel">Persona</button>
      <button class="tabbtn" data-target="concept_panel">Concept</button>
      <button class="tabbtn" data-target="causal_adoption_panel">Causal Adoption</button>
      <button class="tabbtn" data-target="hyper_panel">Hyper Concept</button>
      <button class="tabbtn" data-target="lifecycle_panel">Law Lifecycle</button>
      <button class="tabbtn" data-target="evolution_tree_panel">Evolution Tree</button>
      <button class="tabbtn" data-target="health_panel">Health</button>
      <button class="tabbtn" data-target="anomaly_panel">Anomaly</button>
      <button class="tabbtn" data-target="stabilizer_panel">Stabilizer</button>
      <button class="tabbtn" data-target="daily_report_panel">Daily Report</button>
      <button class="tabbtn" data-target="reasoner_panel">Reasoner Metrics</button>
      <button class="tabbtn" data-target="rule_candidate_panel">Rule Candidates</button>
      <button class="tabbtn" data-target="rule_evolution_panel">Rule Evolution</button>
      <button class="tabbtn" data-target="map_viewer_panel">Map</button>
      <button class="tabbtn" data-target="civilization_dashboard_panel">Civilization</button>
      <button class="tabbtn" data-target="attractor_dashboard_panel">Kernel Attractor</button>
      <button class="tabbtn" data-target="zero_api_dashboard_panel">Zero-API</button>
      <button class="tabbtn" data-target="mini_role_impact_dashboard_panel">Mini Role Impact</button>
      <button class="tabbtn" data-target="kernel_revision_dashboard_panel">Kernel Revision</button>
      <button class="tabbtn" data-target="kernel_longitudinal_dashboard_panel">Kernel Evolution</button>
      <button class="tabbtn" data-target="scheduler_dashboard_panel">Scheduler OS</button>
      <button class="tabbtn" data-target="parallel_mini_reinforcement_panel">Mini Reinforcement</button>
      <button class="tabbtn" data-target="civilization_policy_panel">Civilization Policy</button>
      <button class="tabbtn" data-target="civilization_correction_panel">Civilization Correction</button>
      <button class="tabbtn" data-target="civilization_evolution_panel">Civilization Evolution</button>
      <button class="tabbtn" data-target="civilization_meta_policy_panel">Civilization Meta-Policy</button>
      <button class="tabbtn" data-target="civilization_knowledge_evolution_panel">Civilization Knowledge-Evolution</button>
      <button class="tabbtn" data-target="insight_panel">Insight</button>
      <button class="tabbtn" data-target="insight_law_strength_panel">Insight Law Strength</button>
      <button class="tabbtn" data-target="insight_law_drift_panel">Law Drift Monitor</button>
      <button class="tabbtn" data-target="concept_starmap_panel">Concept StarMap</button>
      <button class="tabbtn" data-target="insight_priority_panel">Insight Priority</button>
      <button class="tabbtn" data-target="insight_injection_panel">Insight Injection</button>
      <button class="tabbtn" data-target="insight_flow_panel">Insight Flow</button>
      <button class="tabbtn" data-target="insight_steering_panel">Insight Steering</button>
      <button class="tabbtn" data-target="structure_strategy_panel">Structure Strategy</button>
      <button class="tabbtn" data-target="step_learning_panel">Step Learning</button>
      <button class="tabbtn" data-target="civilization_index_panel">Civilization Index</button>
      <button class="tabbtn" data-target="civilization_stabilizer_panel">Civilization Auto-Stabilizer</button>
      <button class="tabbtn" data-target="civilization_lattice_panel">Civilization Lattice</button>
      <button class="tabbtn" data-target="civilization_forecast_panel">Civilization Forecast</button>
      <button class="tabbtn" data-target="civilization_navigation_panel">Civilization Navigation</button>
      <button class="tabbtn" data-target="civilization_actuator_panel">Civilization Actuator</button>
      <button class="tabbtn" data-target="civilization_autodrive_panel">Civilization Auto-Drive</button>
      <button class="tabbtn" data-target="civilization_judge_panel">Civilization Judge</button>
      <button class="tabbtn" data-target="civilization_metasupervisor_panel">Civilization Meta-Supervisor</button>
      <button class="tabbtn" data-target="civilization_metapolicy_panel">Civilization Meta-Policy</button>
      <button class="tabbtn" data-target="civilization_policy_orchestrator_panel">Civilization Policy-Orchestrator</button>
      <button class="tabbtn" data-target="civilization_alignment_kernel_panel">Civilization Alignment Kernel</button>
      <button class="tabbtn" data-target="civilization_meta_causality_panel">Civilization Meta-Causality</button>
      <button class="tabbtn" data-target="civilization_causal_decision_panel">Civilization Causal-Decision</button>
      <button class="tabbtn" data-target="civilization_multiagent_panel">Civilization Multi-Agent</button>
      <button class="tabbtn" data-target="civilization_autoexecutor_panel">Civilization Auto-Executor</button>
      <button class="tabbtn" data-target="civilization_autofeedback_panel">Civilization Auto-Feedback</button>
      <button class="tabbtn" data-target="civilization_adaptive_loop_panel">Civilization Adaptive-Loop</button>
      <button class="tabbtn" data-target="civilization_structural_intelligence_panel">Civilization Structural-Intelligence</button>
      <button class="tabbtn" data-target="civilization_structural_evolution_panel">Civilization Structural-Evolution</button>
      <button class="tabbtn" data-target="civilization_structural_coherence_panel">Civilization Structural-Coherence</button>
      <button class="tabbtn" data-target="civilization_structural_field_panel">Civilization Structural-Field</button>
      <button class="tabbtn" data-target="civilization_behavioral_dynamics_panel">Civilization Behavioral-Dynamics</button>
      <button class="tabbtn" data-target="civilization_behavior_evolution_feedback_panel">Behavior-Evolution Feedback</button>
      <button class="tabbtn" data-target="civilization_mini_adapter_panel">Civilization → Mini Adapter</button>
      <button class="tabbtn" data-target="civilization_mini_darwin_multifeedback_panel">Civilization ⇆ Mini ⇆ Darwin</button>
      <button class="tabbtn" data-target="parallel_civilizations_panel">Parallel Civilizations</button>
      <button class="tabbtn" data-target="civilization_diversity_coherence_panel">Civilization Diversity & Coherence</button>
      <button class="tabbtn" data-target="civilization_external_constraints_panel">Civilization External Constraints</button>
      <button class="tabbtn" data-target="civilization_internal_adaptation_panel">Civilization Internal Adaptation</button>
      <button class="tabbtn" data-target="civilization_mini_darwin_adaptive_panel">Civilization Mini/Darwin Adaptive Evolution</button>
      <button class="tabbtn" data-target="civilization_multi_environment_panel">Civilization Multi-Environment Simulation</button>
      <button class="tabbtn" data-target="civilization_environment_branching_panel">Civilization Environment Branching</button>
      <button class="tabbtn" data-target="civilization_environment_evolution_panel">Civilization Environment Evolution</button>
      <button class="tabbtn" data-target="civilization_environment_speciation_panel">Civilization Environment Speciation</button>
      <button class="tabbtn" data-target="civilization_clade_adaptation_panel">Clade-Level Civilization Adaptation</button>
      <button class="tabbtn" data-target="civilization_clade_specialization_panel">Clade Specialization</button>
      <button class="tabbtn" data-target="civilization_clade_interaction_panel">Clade Interaction</button>
      <button class="tabbtn" data-target="civilization_clade_interaction_evolution_panel">Clade Interaction → Evolution</button>
      <button class="tabbtn" data-target="civilization_co_evolution_panel">Co-Evolution</button>
      <button class="tabbtn" data-target="civilization_co_evolution_field_panel">Co-Evolution Field</button>
      <button class="tabbtn" data-target="civilization_field_consolidation_panel">Field Consolidation</button>
      <button class="tabbtn" data-target="civilization_tri_overlayer_integration_panel">Tri-Layer Overlayer Integration</button>
    </div>
    <div id="api_panel" class="panel active">
      <iframe src="{api_rel}"></iframe>
    </div>
    <div id="math_panel" class="panel">
      <iframe src="{math_rel}"></iframe>
    </div>
    <div id="behavior_panel" class="panel">
      <iframe src="{behavior_rel}"></iframe>
    </div>
    <div id="correlation_panel" class="panel">
      <iframe src="{correlation_rel}"></iframe>
    </div>
    <div id="persona_panel" class="panel">
      <iframe src="{persona_rel}"></iframe>
    </div>
    <div id="concept_panel" class="panel">
      <iframe src="{concept_rel}"></iframe>
    </div>
    <div id="causal_adoption_panel" class="panel">
      <iframe src="{causal_adoption_rel}"></iframe>
    </div>
    <div id="hyper_panel" class="panel">
      <iframe src="{hyper_rel}"></iframe>
    </div>
    <div id="lifecycle_panel" class="panel">
      <iframe src="{lifecycle_rel}"></iframe>
    </div>
    <div id="evolution_tree_panel" class="panel">
      <iframe src="{evolution_tree_rel}"></iframe>
    </div>
    <div id="health_panel" class="panel">
      <iframe src="{health_rel}"></iframe>
    </div>
    <div id="anomaly_panel" class="panel">
      <iframe src="{anomaly_rel}"></iframe>
    </div>
    <div id="stabilizer_panel" class="panel">
      <iframe src="{stabilizer_rel}"></iframe>
    </div>
    <div id="daily_report_panel" class="panel">
      <iframe src="{daily_report_rel}"></iframe>
    </div>
    <div id="reasoner_panel" class="panel">
      <iframe src="{reasoner_rel}"></iframe>
    </div>
    <div id="rule_candidate_panel" class="panel">
      <iframe src="{rule_candidate_rel}"></iframe>
    </div>
    <div id="rule_evolution_panel" class="panel">
      <iframe src="{rule_evolution_rel}"></iframe>
    </div>
    <div id="map_viewer_panel" class="panel">
      <iframe src="{map_viewer_rel}"></iframe>
    </div>
    <div id="civilization_dashboard_panel" class="panel">
      <iframe src="{civilization_dashboard_rel}"></iframe>
    </div>
    <div id="attractor_dashboard_panel" class="panel">
      <iframe src="{attractor_dashboard_rel}"></iframe>
    </div>
    <div id="zero_api_dashboard_panel" class="panel">
      <iframe src="{zero_api_dashboard_rel}"></iframe>
    </div>
    <div id="mini_role_impact_dashboard_panel" class="panel">
      <iframe src="{mini_role_impact_dashboard_rel}"></iframe>
    </div>
    <div id="kernel_revision_dashboard_panel" class="panel">
      <iframe src="{kernel_revision_dashboard_rel}"></iframe>
    </div>
    <div id="kernel_longitudinal_dashboard_panel" class="panel">
      <iframe src="{kernel_longitudinal_dashboard_rel}"></iframe>
    </div>
    <div id="scheduler_dashboard_panel" class="panel">
      <iframe src="{scheduler_dashboard_rel}"></iframe>
    </div>
    <div id="parallel_mini_reinforcement_panel" class="panel">
      <iframe src="{parallel_mini_reinforcement_rel}"></iframe>
    </div>
    <div id="civilization_policy_panel" class="panel">
      <iframe src="{civilization_policy_rel}"></iframe>
    </div>
    <div id="civilization_correction_panel" class="panel">
      <iframe src="{civilization_correction_rel}"></iframe>
    </div>
    <div id="civilization_evolution_panel" class="panel">
      <iframe src="{civilization_evolution_rel}"></iframe>
    </div>
    <div id="civilization_meta_policy_panel" class="panel">
      <iframe src="{civilization_meta_policy_rel}"></iframe>
    </div>
    <div id="civilization_knowledge_evolution_panel" class="panel">
      <iframe src="{civilization_knowledge_evolution_rel}"></iframe>
    </div>
    <div id="insight_panel" class="panel">
      <iframe src="{insight_rel}"></iframe>
    </div>
    <div id="insight_law_strength_panel" class="panel">
      <iframe src="{insight_law_strength_rel}"></iframe>
    </div>
    <div id="insight_law_drift_panel" class="panel">
      <iframe src="{insight_law_drift_rel}"></iframe>
    </div>
    <div id="concept_starmap_panel" class="panel">
      <iframe src="{concept_starmap_rel}"></iframe>
    </div>
    <div id="insight_priority_panel" class="panel">
      <iframe src="{insight_priority_rel}"></iframe>
    </div>
    <div id="insight_injection_panel" class="panel">
      <iframe src="{insight_injection_rel}"></iframe>
    </div>
    <div id="insight_flow_panel" class="panel">
      <iframe src="{insight_flow_rel}"></iframe>
    </div>
    <div id="insight_steering_panel" class="panel">
      <iframe src="{insight_steering_rel}"></iframe>
    </div>
    <div id="structure_strategy_panel" class="panel">
      <iframe src="{structure_strategy_rel}"></iframe>
    </div>
    <div id="step_learning_panel" class="panel">
      <iframe src="{step_learning_rel}"></iframe>
    </div>
    <div id="civilization_index_panel" class="panel">
      <iframe src="{civilization_index_rel}"></iframe>
    </div>
    <div id="civilization_stabilizer_panel" class="panel">
      <iframe src="{civilization_stabilizer_rel}"></iframe>
    </div>
    <div id="civilization_lattice_panel" class="panel">
      <iframe src="{civilization_lattice_rel}"></iframe>
    </div>
    <div id="civilization_forecast_panel" class="panel">
      <iframe src="{civilization_forecast_rel}"></iframe>
    </div>
    <div id="civilization_navigation_panel" class="panel">
      <iframe src="{civilization_navigation_rel}"></iframe>
    </div>
    <div id="civilization_actuator_panel" class="panel">
      <iframe src="{civilization_actuator_rel}"></iframe>
    </div>
    <div id="civilization_autodrive_panel" class="panel">
      <iframe src="{civilization_autodrive_rel}"></iframe>
    </div>
    <div id="civilization_judge_panel" class="panel">
      <iframe src="{civilization_judge_rel}"></iframe>
    </div>
    <div id="civilization_metasupervisor_panel" class="panel">
      <iframe src="{civilization_metasupervisor_rel}"></iframe>
    </div>
    <div id="civilization_metapolicy_panel" class="panel">
      <iframe src="{civilization_metapolicy_rel}"></iframe>
    </div>
    <div id="civilization_policy_orchestrator_panel" class="panel">
      <iframe src="{civilization_policy_orchestrator_rel}"></iframe>
    </div>
    <div id="civilization_alignment_kernel_panel" class="panel">
      <iframe src="{civilization_alignment_kernel_rel}"></iframe>
    </div>
    <div id="civilization_meta_causality_panel" class="panel">
      <iframe src="{civilization_meta_causality_rel}"></iframe>
    </div>
    <div id="civilization_causal_decision_panel" class="panel">
      <iframe src="{civilization_causal_decision_rel}"></iframe>
    </div>
    <div id="civilization_multiagent_panel" class="panel">
      <iframe src="{civilization_multiagent_rel}"></iframe>
    </div>
    <div id="civilization_autoexecutor_panel" class="panel">
      <iframe src="{civilization_autoexecutor_rel}"></iframe>
    </div>
    <div id="civilization_autofeedback_panel" class="panel">
      <iframe src="{civilization_autofeedback_rel}"></iframe>
    </div>
    <div id="civilization_adaptive_loop_panel" class="panel">
      <iframe src="{civilization_adaptive_loop_rel}"></iframe>
    </div>
    <div id="civilization_structural_intelligence_panel" class="panel">
      <iframe src="{civilization_structural_intelligence_rel}"></iframe>
    </div>
    <div id="civilization_structural_evolution_panel" class="panel">
      <iframe src="{civilization_structural_evolution_rel}"></iframe>
    </div>
    <div id="civilization_structural_coherence_panel" class="panel">
      <iframe src="{civilization_structural_coherence_rel}"></iframe>
    </div>
    <div id="civilization_structural_field_panel" class="panel">
      <iframe src="{civilization_structural_field_rel}"></iframe>
    </div>
    <div id="civilization_behavioral_dynamics_panel" class="panel">
      <iframe src="{civilization_behavioral_dynamics_rel}"></iframe>
    </div>
    <div id="civilization_behavior_evolution_feedback_panel" class="panel">
      <iframe src="{civilization_behavior_evolution_feedback_rel}"></iframe>
    </div>
    <div id="civilization_mini_adapter_panel" class="panel">
      <iframe src="{civilization_mini_adapter_rel}"></iframe>
    </div>
    <div id="civilization_mini_darwin_multifeedback_panel" class="panel">
      <iframe src="{civilization_mini_darwin_multifeedback_rel}"></iframe>
    </div>
    <div id="parallel_civilizations_panel" class="panel">
      <iframe src="{parallel_civilizations_rel}"></iframe>
    </div>
    <div id="civilization_diversity_coherence_panel" class="panel">
      <iframe src="{civilization_diversity_coherence_rel}"></iframe>
    </div>
    <div id="civilization_external_constraints_panel" class="panel">
      <iframe src="{civilization_external_constraints_rel}"></iframe>
    </div>
    <div id="civilization_internal_adaptation_panel" class="panel">
      <iframe src="{civilization_internal_adaptation_rel}"></iframe>
    </div>
    <div id="civilization_mini_darwin_adaptive_panel" class="panel">
      <iframe src="{civilization_mini_darwin_adaptive_rel}"></iframe>
    </div>
    <div id="civilization_multi_environment_panel" class="panel">
      <iframe src="{civilization_multi_environment_rel}"></iframe>
    </div>
    <div id="civilization_environment_branching_panel" class="panel">
      <iframe src="{civilization_environment_branching_rel}"></iframe>
    </div>
    <div id="civilization_environment_evolution_panel" class="panel">
      <iframe src="{civilization_environment_evolution_rel}"></iframe>
    </div>
    <div id="civilization_environment_speciation_panel" class="panel">
      <iframe src="{civilization_environment_speciation_rel}"></iframe>
    </div>
    <div id="civilization_clade_adaptation_panel" class="panel">
      <iframe src="{civilization_clade_adaptation_rel}"></iframe>
    </div>
    <div id="civilization_clade_specialization_panel" class="panel">
      <iframe src="{civilization_clade_specialization_rel}"></iframe>
    </div>
    <div id="civilization_clade_interaction_panel" class="panel">
      <iframe src="{civilization_clade_interaction_rel}"></iframe>
    </div>
    <div id="civilization_clade_interaction_evolution_panel" class="panel">
      <iframe src="{civilization_clade_interaction_evolution_rel}"></iframe>
    </div>
    <div id="civilization_co_evolution_panel" class="panel">
      <iframe src="{civilization_co_evolution_rel}"></iframe>
    </div>
    <div id="civilization_co_evolution_field_panel" class="panel">
      <iframe src="{civilization_co_evolution_field_rel}"></iframe>
    </div>
    <div id="civilization_field_consolidation_panel" class="panel">
      <iframe src="{civilization_field_consolidation_rel}"></iframe>
    </div>
    <div id="civilization_tri_overlayer_integration_panel" class="panel">
      <iframe src="{civilization_tri_overlayer_integration_rel}"></iframe>
    </div>
  </div>
  <script>
    const buttons = Array.from(document.querySelectorAll(".tabbtn"));
    const panels = Array.from(document.querySelectorAll(".panel"));
    for (const btn of buttons) {{
      btn.addEventListener("click", () => {{
        const target = btn.getAttribute("data-target");
        for (const b of buttons) b.classList.remove("active");
        for (const p of panels) p.classList.remove("active");
        btn.classList.add("active");
        document.getElementById(target).classList.add("active");
      }});
    }}
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build unified research center page.")
    parser.add_argument(
        "--api-dashboard",
        default="no_stall/ab_test/dashboard/api_law_dashboard.html",
        help="Path to API dashboard HTML",
    )
    parser.add_argument(
        "--math-dashboard",
        default="no_stall/mini_math/dashboard/math_research_dashboard.html",
        help="Path to math dashboard HTML",
    )
    parser.add_argument(
        "--behavior-dashboard",
        default="no_stall/mini_behavior/dashboard/behavior_dashboard.html",
        help="Path to behavior dashboard HTML",
    )
    parser.add_argument(
        "--correlation-dashboard",
        default="no_stall/research/correlation_dashboard.html",
        help="Path to correlation dashboard HTML",
    )
    parser.add_argument(
        "--persona-dashboard",
        default="no_stall/mini_behavior/dashboard/persona_dashboard.html",
        help="Path to persona dashboard HTML",
    )
    parser.add_argument(
        "--concept-dashboard",
        default="no_stall/concept_digger/dashboard/concept_digger_dashboard.html",
        help="Path to concept digger dashboard HTML",
    )
    parser.add_argument(
        "--causal-adoption-dashboard",
        default="no_stall/research/causal_adoption_dashboard.html",
        help="Path to causal adoption dashboard HTML",
    )
    parser.add_argument(
        "--hyper-dashboard",
        default="no_stall/research/hyper_dashboard.html",
        help="Path to hyper dashboard HTML",
    )
    parser.add_argument(
        "--lifecycle-dashboard",
        default="no_stall/research/law_lifecycle_dashboard.html",
        help="Path to law lifecycle dashboard HTML",
    )
    parser.add_argument(
        "--evolution-tree-dashboard",
        default="no_stall/research/evolution_tree_dashboard.html",
        help="Path to evolution tree dashboard HTML",
    )
    parser.add_argument(
        "--health-dashboard",
        default="no_stall/research/health_dashboard.html",
        help="Path to health dashboard HTML",
    )
    parser.add_argument(
        "--anomaly-dashboard",
        default="no_stall/research/anomaly_dashboard.html",
        help="Path to anomaly dashboard HTML",
    )
    parser.add_argument(
        "--stabilizer-dashboard",
        default="no_stall/research/stabilizer_dashboard.html",
        help="Path to stabilizer dashboard HTML",
    )
    parser.add_argument(
        "--daily-report-dashboard",
        default="no_stall/research/daily_research_report.html",
        help="Path to daily report dashboard HTML",
    )
    parser.add_argument(
        "--reasoner-dashboard",
        default="no_stall/research/reasoner_daily_report.html",
        help="Path to reasoner daily dashboard HTML",
    )
    parser.add_argument(
        "--rule-candidate-dashboard",
        default="no_stall/research/rule_candidate_v1.html",
        help="Path to rule candidate dashboard HTML",
    )
    parser.add_argument(
        "--rule-evolution-dashboard",
        default="no_stall/research/rule_evolution_monitor.html",
        help="Path to rule evolution monitor dashboard HTML",
    )
    parser.add_argument(
        "--map-viewer-dashboard",
        default="nostall_os/map_layer/map_viewer.html",
        help="Path to map viewer dashboard HTML",
    )
    parser.add_argument(
        "--civilization-dashboard",
        default="no_stall/research/civilization_dashboard.html",
        help="Path to civilization dashboard HTML",
    )
    parser.add_argument(
        "--attractor-dashboard",
        default="no_stall/map_kernel/attractor_dashboard.html",
        help="Path to attractor dashboard HTML",
    )
    parser.add_argument(
        "--zero-api-dashboard",
        default="no_stall/map_kernel/zero_api_dashboard.html",
        help="Path to zero-api dashboard HTML",
    )
    parser.add_argument(
        "--mini-role-impact-dashboard",
        default="no_stall/map_kernel/mini_role_impact_dashboard.html",
        help="Path to mini role impact dashboard HTML",
    )
    parser.add_argument(
        "--kernel-revision-dashboard",
        default="no_stall/map_kernel/kernel_revision_dashboard.html",
        help="Path to kernel revision dashboard HTML",
    )
    parser.add_argument(
        "--kernel-longitudinal-dashboard",
        default="no_stall/map_kernel/kernel_longitudinal_dashboard.html",
        help="Path to kernel longitudinal dashboard HTML",
    )
    parser.add_argument(
        "--scheduler-dashboard",
        default="no_stall/scheduler/scheduler_dashboard.html",
        help="Path to scheduler OS dashboard HTML",
    )
    parser.add_argument(
        "--parallel-mini-reinforcement-dashboard",
        default="no_stall/dashboard/parallel_mini_reinforcement_dashboard_v02.html",
        help="Path to parallel mini reinforcement dashboard HTML",
    )
    parser.add_argument(
        "--civilization-policy-dashboard",
        default="no_stall/dashboard/civilization_policy_dashboard_v01.html",
        help="Path to civilization policy dashboard HTML",
    )
    parser.add_argument(
        "--civilization-correction-dashboard",
        default="no_stall/dashboard/civilization_correction_dashboard_v01.html",
        help="Path to civilization correction dashboard HTML",
    )
    parser.add_argument(
        "--civilization-evolution-dashboard",
        default="no_stall/dashboard/civilization_evolution_dashboard_v01.html",
        help="Path to civilization evolution dashboard HTML",
    )
    parser.add_argument(
        "--civilization-meta-policy-dashboard",
        default="no_stall/dashboard/civilization_meta_policy_dashboard_v01.html",
        help="Path to civilization meta-policy dashboard HTML",
    )
    parser.add_argument(
        "--civilization-knowledge-evolution-dashboard",
        default="no_stall/dashboard/civilization_knowledge_evolution_dashboard_v01.html",
        help="Path to civilization knowledge evolution dashboard HTML",
    )
    parser.add_argument(
        "--insight-dashboard",
        default="no_stall/research/insight_dashboard.html",
        help="Path to insight dashboard HTML",
    )
    parser.add_argument(
        "--insight-law-strength-dashboard",
        default="no_stall/research/insight_law_strength_dashboard.html",
        help="Path to insight law strength dashboard HTML",
    )
    parser.add_argument(
        "--insight-law-drift-dashboard",
        default="no_stall/research/insight_law_drift_dashboard.html",
        help="Path to insight law drift dashboard HTML",
    )
    parser.add_argument(
        "--concept-starmap-dashboard",
        default="no_stall/research/concept_starmap_dashboard.html",
        help="Path to concept starmap dashboard HTML",
    )
    parser.add_argument(
        "--insight-priority-dashboard",
        default="no_stall/research/insight_priority_dashboard.html",
        help="Path to insight priority dashboard HTML",
    )
    parser.add_argument(
        "--insight-injection-dashboard",
        default="no_stall/research/insight_injection_dashboard.html",
        help="Path to insight injection dashboard HTML",
    )
    parser.add_argument(
        "--insight-flow-dashboard",
        default="no_stall/research/insight_flow_dashboard.html",
        help="Path to insight flow dashboard HTML",
    )
    parser.add_argument(
        "--insight-steering-dashboard",
        default="no_stall/research/insight_steering_dashboard.html",
        help="Path to insight steering dashboard HTML",
    )
    parser.add_argument(
        "--structure-strategy-dashboard",
        default="no_stall/dashboard/structure_strategy_dashboard.html",
        help="Path to structure strategy dashboard HTML",
    )
    parser.add_argument(
        "--step-learning-dashboard",
        default="no_stall/dashboard/step_learning_dashboard.html",
        help="Path to step learning dashboard HTML",
    )
    parser.add_argument(
        "--civilization-index-dashboard",
        default="no_stall/research/civilization_index_dashboard.html",
        help="Path to civilization index dashboard HTML",
    )
    parser.add_argument(
        "--civilization-stabilizer-dashboard",
        default="no_stall/research/civilization_stabilizer_dashboard.html",
        help="Path to civilization auto-stabilizer dashboard HTML",
    )
    parser.add_argument(
        "--civilization-lattice-dashboard",
        default="no_stall/research/civilization_lattice_dashboard.html",
        help="Path to civilization lattice dashboard HTML",
    )
    parser.add_argument(
        "--civilization-forecast-dashboard",
        default="no_stall/research/civilization_forecast_dashboard.html",
        help="Path to civilization forecast dashboard HTML",
    )
    parser.add_argument(
        "--civilization-navigation-dashboard",
        default="no_stall/research/civilization_navigation_dashboard.html",
        help="Path to civilization navigation dashboard HTML",
    )
    parser.add_argument(
        "--civilization-actuator-dashboard",
        default="no_stall/research/civilization_actuator_dashboard.html",
        help="Path to civilization actuator dashboard HTML",
    )
    parser.add_argument(
        "--civilization-autodrive-dashboard",
        default="no_stall/research/civilization_autodrive_dashboard.html",
        help="Path to civilization auto-drive dashboard HTML",
    )
    parser.add_argument(
        "--civilization-judge-dashboard",
        default="no_stall/research/civilization_judge_dashboard.html",
        help="Path to civilization judge dashboard HTML",
    )
    parser.add_argument(
        "--civilization-metasupervisor-dashboard",
        default="no_stall/research/civilization_metasupervisor_dashboard.html",
        help="Path to civilization meta-supervisor dashboard HTML",
    )
    parser.add_argument(
        "--civilization-metapolicy-dashboard",
        default="no_stall/research/civilization_metapolicy_dashboard.html",
        help="Path to civilization meta-policy dashboard HTML",
    )
    parser.add_argument(
        "--civilization-policy-orchestrator-dashboard",
        default="no_stall/research/civilization_policy_orchestrator_dashboard.html",
        help="Path to civilization policy-orchestrator dashboard HTML",
    )
    parser.add_argument(
        "--civilization-alignment-kernel-dashboard",
        default="no_stall/research/civilization_alignment_kernel_dashboard.html",
        help="Path to civilization alignment kernel dashboard HTML",
    )
    parser.add_argument(
        "--civilization-meta-causality-dashboard",
        default="no_stall/research/civilization_meta_causality_dashboard.html",
        help="Path to civilization meta-causality dashboard HTML",
    )
    parser.add_argument(
        "--civilization-causal-decision-dashboard",
        default="no_stall/research/civilization_causal_decision_dashboard.html",
        help="Path to civilization causal-decision dashboard HTML",
    )
    parser.add_argument(
        "--civilization-multiagent-dashboard",
        default="no_stall/research/civilization_multiagent_dashboard.html",
        help="Path to civilization multi-agent dashboard HTML",
    )
    parser.add_argument(
        "--civilization-autoexecutor-dashboard",
        default="no_stall/research/civilization_autoexecutor_dashboard.html",
        help="Path to civilization auto-executor dashboard HTML",
    )
    parser.add_argument(
        "--civilization-autofeedback-dashboard",
        default="no_stall/research/civilization_autofeedback_dashboard.html",
        help="Path to civilization auto-feedback dashboard HTML",
    )
    parser.add_argument(
        "--civilization-adaptive-loop-dashboard",
        default="no_stall/research/civilization_adaptive_loop_dashboard.html",
        help="Path to civilization adaptive-loop dashboard HTML",
    )
    parser.add_argument(
        "--civilization-structural-intelligence-dashboard",
        default="no_stall/research/civilization_structural_intelligence_dashboard.html",
        help="Path to civilization structural-intelligence dashboard HTML",
    )
    parser.add_argument(
        "--civilization-structural-evolution-dashboard",
        default="no_stall/research/civilization_structural_evolution_dashboard.html",
        help="Path to civilization structural-evolution dashboard HTML",
    )
    parser.add_argument(
        "--civilization-structural-coherence-dashboard",
        default="no_stall/research/civilization_structural_coherence_dashboard.html",
        help="Path to civilization structural-coherence dashboard HTML",
    )
    parser.add_argument(
        "--civilization-structural-field-dashboard",
        default="no_stall/research/civilization_structural_field_dashboard.html",
        help="Path to civilization structural-field dashboard HTML",
    )
    parser.add_argument(
        "--civilization-behavioral-dynamics-dashboard",
        default="no_stall/research/civilization_behavioral_dynamics_dashboard.html",
        help="Path to civilization behavioral-dynamics dashboard HTML",
    )
    parser.add_argument(
        "--civilization-behavior-evolution-feedback-dashboard",
        default="no_stall/research/civilization_behavior_evolution_feedback_dashboard.html",
        help="Path to civilization behavior-evolution feedback dashboard HTML",
    )
    parser.add_argument(
        "--civilization-mini-adapter-dashboard",
        default="no_stall/research/civilization_mini_adapter_dashboard.html",
        help="Path to civilization mini adapter dashboard HTML",
    )
    parser.add_argument(
        "--civilization-mini-darwin-multifeedback-dashboard",
        default="no_stall/research/civilization_mini_darwin_multifeedback_dashboard.html",
        help="Path to civilization mini-darwin multi-feedback dashboard HTML",
    )
    parser.add_argument(
        "--parallel-civilizations-dashboard",
        default="no_stall/research/parallel_civilizations_dashboard.html",
        help="Path to parallel civilizations dashboard HTML",
    )
    parser.add_argument(
        "--civilization-diversity-coherence-dashboard",
        default="no_stall/research/civilization_diversity_coherence_dashboard.html",
        help="Path to civilization diversity/coherence dashboard HTML",
    )
    parser.add_argument(
        "--civilization-external-constraints-dashboard",
        default="no_stall/research/civilization_external_constraints_dashboard.html",
        help="Path to civilization external constraints dashboard HTML",
    )
    parser.add_argument(
        "--civilization-internal-adaptation-dashboard",
        default="no_stall/research/civilization_internal_adaptation_dashboard.html",
        help="Path to civilization internal adaptation dashboard HTML",
    )
    parser.add_argument(
        "--civilization-mini-darwin-adaptive-dashboard",
        default="no_stall/research/civilization_mini_darwin_adaptive_evolution_dashboard.html",
        help="Path to civilization mini/darwin adaptive evolution dashboard HTML",
    )
    parser.add_argument(
        "--civilization-multi-environment-dashboard",
        default="no_stall/research/civilization_multi_environment_dashboard.html",
        help="Path to civilization multi-environment dashboard HTML",
    )
    parser.add_argument(
        "--civilization-environment-branching-dashboard",
        default="no_stall/research/civilization_environment_branching_dashboard.html",
        help="Path to civilization environment branching dashboard HTML",
    )
    parser.add_argument(
        "--civilization-environment-evolution-dashboard",
        default="no_stall/research/civilization_environment_evolution_dashboard.html",
        help="Path to civilization environment evolution dashboard HTML",
    )
    parser.add_argument(
        "--civilization-environment-speciation-dashboard",
        default="no_stall/research/civilization_environment_speciation_dashboard.html",
        help="Path to civilization environment speciation dashboard HTML",
    )
    parser.add_argument(
        "--civilization-clade-adaptation-dashboard",
        default="no_stall/research/civilization_clade_adaptation_dashboard.html",
        help="Path to civilization clade adaptation dashboard HTML",
    )
    parser.add_argument(
        "--civilization-clade-specialization-dashboard",
        default="no_stall/research/civilization_clade_specialization_dashboard.html",
        help="Path to civilization clade specialization dashboard HTML",
    )
    parser.add_argument(
        "--civilization-clade-interaction-dashboard",
        default="no_stall/research/civilization_clade_interaction_dashboard.html",
        help="Path to civilization clade interaction dashboard HTML",
    )
    parser.add_argument(
        "--civilization-clade-interaction-evolution-dashboard",
        default="no_stall/research/civilization_clade_interaction_evolution_dashboard.html",
        help="Path to civilization clade interaction evolution dashboard HTML",
    )
    parser.add_argument(
        "--civilization-co-evolution-dashboard",
        default="no_stall/research/civilization_co_evolution_dashboard.html",
        help="Path to civilization co-evolution dashboard HTML",
    )
    parser.add_argument(
        "--civilization-co-evolution-field-dashboard",
        default="no_stall/research/civilization_co_evolution_field_dashboard.html",
        help="Path to civilization co-evolution field dashboard HTML",
    )
    parser.add_argument(
        "--civilization-field-consolidation-dashboard",
        default="no_stall/research/civilization_field_consolidation_dashboard.html",
        help="Path to civilization field consolidation dashboard HTML",
    )
    parser.add_argument(
        "--civilization-tri-overlayer-integration-dashboard",
        default="no_stall/research/civilization_tri_overlayer_integration_dashboard.html",
        help="Path to civilization tri-overlayer integration dashboard HTML",
    )
    parser.add_argument(
        "--output-html",
        default="no_stall/dashboard/research_center.html",
        help="Output integrated HTML",
    )
    parser.add_argument(
        "--output-meta",
        default="no_stall/dashboard/research_center_meta.json",
        help="Output metadata JSON",
    )
    args = parser.parse_args()

    api_path = Path(args.api_dashboard)
    math_path = Path(args.math_dashboard)
    behavior_path = Path(args.behavior_dashboard)
    correlation_path = Path(args.correlation_dashboard)
    persona_path = Path(args.persona_dashboard)
    concept_path = Path(args.concept_dashboard)
    causal_adoption_path = Path(args.causal_adoption_dashboard)
    hyper_path = Path(args.hyper_dashboard)
    lifecycle_path = Path(args.lifecycle_dashboard)
    evolution_tree_path = Path(args.evolution_tree_dashboard)
    health_path = Path(args.health_dashboard)
    anomaly_path = Path(args.anomaly_dashboard)
    stabilizer_path = Path(args.stabilizer_dashboard)
    daily_report_path = Path(args.daily_report_dashboard)
    reasoner_path = Path(args.reasoner_dashboard)
    rule_candidate_path = Path(args.rule_candidate_dashboard)
    rule_evolution_path = Path(args.rule_evolution_dashboard)
    map_viewer_path = Path(args.map_viewer_dashboard)
    civilization_dashboard_path = Path(args.civilization_dashboard)
    attractor_dashboard_path = Path(args.attractor_dashboard)
    zero_api_dashboard_path = Path(args.zero_api_dashboard)
    mini_role_impact_dashboard_path = Path(args.mini_role_impact_dashboard)
    kernel_revision_dashboard_path = Path(args.kernel_revision_dashboard)
    kernel_longitudinal_dashboard_path = Path(args.kernel_longitudinal_dashboard)
    scheduler_dashboard_path = Path(args.scheduler_dashboard)
    parallel_mini_reinforcement_path = Path(args.parallel_mini_reinforcement_dashboard)
    civilization_policy_path = Path(args.civilization_policy_dashboard)
    civilization_correction_path = Path(args.civilization_correction_dashboard)
    civilization_evolution_path = Path(args.civilization_evolution_dashboard)
    civilization_meta_policy_path = Path(args.civilization_meta_policy_dashboard)
    civilization_knowledge_evolution_path = Path(args.civilization_knowledge_evolution_dashboard)
    insight_path = Path(args.insight_dashboard)
    insight_law_strength_path = Path(args.insight_law_strength_dashboard)
    insight_law_drift_path = Path(args.insight_law_drift_dashboard)
    concept_starmap_path = Path(args.concept_starmap_dashboard)
    insight_priority_path = Path(args.insight_priority_dashboard)
    insight_injection_path = Path(args.insight_injection_dashboard)
    insight_flow_path = Path(args.insight_flow_dashboard)
    insight_steering_path = Path(args.insight_steering_dashboard)
    structure_strategy_path = Path(args.structure_strategy_dashboard)
    step_learning_path = Path(args.step_learning_dashboard)
    civilization_index_path = Path(args.civilization_index_dashboard)
    civilization_stabilizer_path = Path(args.civilization_stabilizer_dashboard)
    civilization_lattice_path = Path(args.civilization_lattice_dashboard)
    civilization_forecast_path = Path(args.civilization_forecast_dashboard)
    civilization_navigation_path = Path(args.civilization_navigation_dashboard)
    civilization_actuator_path = Path(args.civilization_actuator_dashboard)
    civilization_autodrive_path = Path(args.civilization_autodrive_dashboard)
    civilization_judge_path = Path(args.civilization_judge_dashboard)
    civilization_metasupervisor_path = Path(args.civilization_metasupervisor_dashboard)
    civilization_metapolicy_path = Path(args.civilization_metapolicy_dashboard)
    civilization_policy_orchestrator_path = Path(args.civilization_policy_orchestrator_dashboard)
    civilization_alignment_kernel_path = Path(args.civilization_alignment_kernel_dashboard)
    civilization_meta_causality_path = Path(args.civilization_meta_causality_dashboard)
    civilization_causal_decision_path = Path(args.civilization_causal_decision_dashboard)
    civilization_multiagent_path = Path(args.civilization_multiagent_dashboard)
    civilization_autoexecutor_path = Path(args.civilization_autoexecutor_dashboard)
    civilization_autofeedback_path = Path(args.civilization_autofeedback_dashboard)
    civilization_adaptive_loop_path = Path(args.civilization_adaptive_loop_dashboard)
    civilization_structural_intelligence_path = Path(args.civilization_structural_intelligence_dashboard)
    civilization_structural_evolution_path = Path(args.civilization_structural_evolution_dashboard)
    civilization_structural_coherence_path = Path(args.civilization_structural_coherence_dashboard)
    civilization_structural_field_path = Path(args.civilization_structural_field_dashboard)
    civilization_behavioral_dynamics_path = Path(args.civilization_behavioral_dynamics_dashboard)
    civilization_behavior_evolution_feedback_path = Path(args.civilization_behavior_evolution_feedback_dashboard)
    civilization_mini_adapter_path = Path(args.civilization_mini_adapter_dashboard)
    civilization_mini_darwin_multifeedback_path = Path(args.civilization_mini_darwin_multifeedback_dashboard)
    parallel_civilizations_path = Path(args.parallel_civilizations_dashboard)
    civilization_diversity_coherence_path = Path(args.civilization_diversity_coherence_dashboard)
    civilization_external_constraints_path = Path(args.civilization_external_constraints_dashboard)
    civilization_internal_adaptation_path = Path(args.civilization_internal_adaptation_dashboard)
    civilization_mini_darwin_adaptive_path = Path(args.civilization_mini_darwin_adaptive_dashboard)
    civilization_multi_environment_path = Path(args.civilization_multi_environment_dashboard)
    civilization_environment_branching_path = Path(args.civilization_environment_branching_dashboard)
    civilization_environment_evolution_path = Path(args.civilization_environment_evolution_dashboard)
    civilization_environment_speciation_path = Path(args.civilization_environment_speciation_dashboard)
    civilization_clade_adaptation_path = Path(args.civilization_clade_adaptation_dashboard)
    civilization_clade_specialization_path = Path(args.civilization_clade_specialization_dashboard)
    civilization_clade_interaction_path = Path(args.civilization_clade_interaction_dashboard)
    civilization_clade_interaction_evolution_path = Path(args.civilization_clade_interaction_evolution_dashboard)
    civilization_co_evolution_path = Path(args.civilization_co_evolution_dashboard)
    civilization_co_evolution_field_path = Path(args.civilization_co_evolution_field_dashboard)
    civilization_field_consolidation_path = Path(args.civilization_field_consolidation_dashboard)
    civilization_tri_overlayer_integration_path = Path(args.civilization_tri_overlayer_integration_dashboard)
    out_html = Path(args.output_html)
    out_meta = Path(args.output_meta)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_meta.parent.mkdir(parents=True, exist_ok=True)

    api_meta = _file_meta(api_path)
    math_meta = _file_meta(math_path)
    behavior_meta = _file_meta(behavior_path)
    correlation_meta = _file_meta(correlation_path)
    persona_meta = _file_meta(persona_path)
    concept_meta = _file_meta(concept_path)
    causal_adoption_meta = _file_meta(causal_adoption_path)
    hyper_meta = _file_meta(hyper_path)
    lifecycle_meta = _file_meta(lifecycle_path)
    evolution_tree_meta = _file_meta(evolution_tree_path)
    health_meta = _file_meta(health_path)
    anomaly_meta = _file_meta(anomaly_path)
    stabilizer_meta = _file_meta(stabilizer_path)
    daily_report_meta = _file_meta(daily_report_path)
    reasoner_meta = _file_meta(reasoner_path)
    rule_candidate_meta = _file_meta(rule_candidate_path)
    rule_evolution_meta = _file_meta(rule_evolution_path)
    map_viewer_meta = _file_meta(map_viewer_path)
    civilization_dashboard_meta = _file_meta(civilization_dashboard_path)
    attractor_dashboard_meta = _file_meta(attractor_dashboard_path)
    zero_api_dashboard_meta = _file_meta(zero_api_dashboard_path)
    mini_role_impact_dashboard_meta = _file_meta(mini_role_impact_dashboard_path)
    kernel_revision_dashboard_meta = _file_meta(kernel_revision_dashboard_path)
    kernel_longitudinal_dashboard_meta = _file_meta(kernel_longitudinal_dashboard_path)
    scheduler_dashboard_meta = _file_meta(scheduler_dashboard_path)
    parallel_mini_reinforcement_meta = _file_meta(parallel_mini_reinforcement_path)
    civilization_policy_meta = _file_meta(civilization_policy_path)
    civilization_correction_meta = _file_meta(civilization_correction_path)
    civilization_evolution_meta = _file_meta(civilization_evolution_path)
    civilization_meta_policy_meta = _file_meta(civilization_meta_policy_path)
    civilization_knowledge_evolution_meta = _file_meta(civilization_knowledge_evolution_path)
    insight_meta = _file_meta(insight_path)
    insight_law_strength_meta = _file_meta(insight_law_strength_path)
    insight_law_drift_meta = _file_meta(insight_law_drift_path)
    concept_starmap_meta = _file_meta(concept_starmap_path)
    insight_priority_meta = _file_meta(insight_priority_path)
    insight_injection_meta = _file_meta(insight_injection_path)
    insight_flow_meta = _file_meta(insight_flow_path)
    insight_steering_meta = _file_meta(insight_steering_path)
    structure_strategy_meta = _file_meta(structure_strategy_path)
    step_learning_meta = _file_meta(step_learning_path)
    civilization_index_meta = _file_meta(civilization_index_path)
    civilization_stabilizer_meta = _file_meta(civilization_stabilizer_path)
    civilization_lattice_meta = _file_meta(civilization_lattice_path)
    civilization_forecast_meta = _file_meta(civilization_forecast_path)
    civilization_navigation_meta = _file_meta(civilization_navigation_path)
    civilization_actuator_meta = _file_meta(civilization_actuator_path)
    civilization_autodrive_meta = _file_meta(civilization_autodrive_path)
    civilization_judge_meta = _file_meta(civilization_judge_path)
    civilization_metasupervisor_meta = _file_meta(civilization_metasupervisor_path)
    civilization_metapolicy_meta = _file_meta(civilization_metapolicy_path)
    civilization_policy_orchestrator_meta = _file_meta(civilization_policy_orchestrator_path)
    civilization_alignment_kernel_meta = _file_meta(civilization_alignment_kernel_path)
    civilization_meta_causality_meta = _file_meta(civilization_meta_causality_path)
    civilization_causal_decision_meta = _file_meta(civilization_causal_decision_path)
    civilization_multiagent_meta = _file_meta(civilization_multiagent_path)
    civilization_autoexecutor_meta = _file_meta(civilization_autoexecutor_path)
    civilization_autofeedback_meta = _file_meta(civilization_autofeedback_path)
    civilization_adaptive_loop_meta = _file_meta(civilization_adaptive_loop_path)
    civilization_structural_intelligence_meta = _file_meta(civilization_structural_intelligence_path)
    civilization_structural_evolution_meta = _file_meta(civilization_structural_evolution_path)
    civilization_structural_coherence_meta = _file_meta(civilization_structural_coherence_path)
    civilization_structural_field_meta = _file_meta(civilization_structural_field_path)
    civilization_behavioral_dynamics_meta = _file_meta(civilization_behavioral_dynamics_path)
    civilization_behavior_evolution_feedback_meta = _file_meta(civilization_behavior_evolution_feedback_path)
    civilization_mini_adapter_meta = _file_meta(civilization_mini_adapter_path)
    civilization_mini_darwin_multifeedback_meta = _file_meta(civilization_mini_darwin_multifeedback_path)
    parallel_civilizations_meta = _file_meta(parallel_civilizations_path)
    civilization_diversity_coherence_meta = _file_meta(civilization_diversity_coherence_path)
    civilization_external_constraints_meta = _file_meta(civilization_external_constraints_path)
    civilization_internal_adaptation_meta = _file_meta(civilization_internal_adaptation_path)
    civilization_mini_darwin_adaptive_meta = _file_meta(civilization_mini_darwin_adaptive_path)
    civilization_multi_environment_meta = _file_meta(civilization_multi_environment_path)
    civilization_environment_branching_meta = _file_meta(civilization_environment_branching_path)
    civilization_environment_evolution_meta = _file_meta(civilization_environment_evolution_path)
    civilization_environment_speciation_meta = _file_meta(civilization_environment_speciation_path)
    civilization_clade_adaptation_meta = _file_meta(civilization_clade_adaptation_path)
    civilization_clade_specialization_meta = _file_meta(civilization_clade_specialization_path)
    civilization_clade_interaction_meta = _file_meta(civilization_clade_interaction_path)
    civilization_clade_interaction_evolution_meta = _file_meta(civilization_clade_interaction_evolution_path)
    civilization_co_evolution_meta = _file_meta(civilization_co_evolution_path)
    civilization_co_evolution_field_meta = _file_meta(civilization_co_evolution_field_path)
    civilization_field_consolidation_meta = _file_meta(civilization_field_consolidation_path)
    civilization_tri_overlayer_integration_meta = _file_meta(civilization_tri_overlayer_integration_path)

    api_rel = "../ab_test/dashboard/api_law_dashboard.html"
    math_rel = "../mini_math/dashboard/math_research_dashboard.html"
    behavior_rel = "../mini_behavior/dashboard/behavior_dashboard.html"
    correlation_rel = "../research/correlation_dashboard.html"
    persona_rel = "../mini_behavior/dashboard/persona_dashboard.html"
    concept_rel = "../concept_digger/dashboard/concept_digger_dashboard.html"
    causal_adoption_rel = "../research/causal_adoption_dashboard.html"
    hyper_rel = "../research/hyper_dashboard.html"
    lifecycle_rel = "../research/law_lifecycle_dashboard.html"
    evolution_tree_rel = "../research/evolution_tree_dashboard.html"
    health_rel = "../research/health_dashboard.html"
    anomaly_rel = "../research/anomaly_dashboard.html"
    stabilizer_rel = "../research/stabilizer_dashboard.html"
    daily_report_rel = "../research/daily_research_report.html"
    reasoner_rel = "../research/reasoner_daily_report.html"
    rule_candidate_rel = "../research/rule_candidate_v1.html"
    rule_evolution_rel = "../research/rule_evolution_monitor.html"
    map_viewer_rel = "../../nostall_os/map_layer/map_viewer.html"
    civilization_dashboard_rel = "../research/civilization_dashboard.html"
    attractor_dashboard_rel = "../map_kernel/attractor_dashboard.html"
    zero_api_dashboard_rel = "../map_kernel/zero_api_dashboard.html"
    mini_role_impact_dashboard_rel = "../map_kernel/mini_role_impact_dashboard.html"
    kernel_revision_dashboard_rel = "../map_kernel/kernel_revision_dashboard.html"
    kernel_longitudinal_dashboard_rel = "../map_kernel/kernel_longitudinal_dashboard.html"
    scheduler_dashboard_rel = "../scheduler/scheduler_dashboard.html"
    parallel_mini_reinforcement_rel = "parallel_mini_reinforcement_dashboard_v02.html"
    civilization_policy_rel = "civilization_policy_dashboard_v01.html"
    civilization_correction_rel = "civilization_correction_dashboard_v01.html"
    civilization_evolution_rel = "civilization_evolution_dashboard_v01.html"
    civilization_meta_policy_rel = "civilization_meta_policy_dashboard_v01.html"
    civilization_knowledge_evolution_rel = "civilization_knowledge_evolution_dashboard_v01.html"
    insight_rel = "../research/insight_dashboard.html"
    insight_law_strength_rel = "../research/insight_law_strength_dashboard.html"
    insight_law_drift_rel = "../research/insight_law_drift_dashboard.html"
    concept_starmap_rel = "../research/concept_starmap_dashboard.html"
    insight_priority_rel = "../research/insight_priority_dashboard.html"
    insight_injection_rel = "../research/insight_injection_dashboard.html"
    insight_flow_rel = "../research/insight_flow_dashboard.html"
    insight_steering_rel = "../research/insight_steering_dashboard.html"
    structure_strategy_rel = "structure_strategy_dashboard.html"
    step_learning_rel = "step_learning_dashboard.html"
    civilization_index_rel = "../research/civilization_index_dashboard.html"
    civilization_stabilizer_rel = "../research/civilization_stabilizer_dashboard.html"
    civilization_lattice_rel = "../research/civilization_lattice_dashboard.html"
    civilization_forecast_rel = "../research/civilization_forecast_dashboard.html"
    civilization_navigation_rel = "../research/civilization_navigation_dashboard.html"
    civilization_actuator_rel = "../research/civilization_actuator_dashboard.html"
    civilization_autodrive_rel = "../research/civilization_autodrive_dashboard.html"
    civilization_judge_rel = "../research/civilization_judge_dashboard.html"
    civilization_metasupervisor_rel = "../research/civilization_metasupervisor_dashboard.html"
    civilization_metapolicy_rel = "../research/civilization_metapolicy_dashboard.html"
    civilization_policy_orchestrator_rel = "../research/civilization_policy_orchestrator_dashboard.html"
    civilization_alignment_kernel_rel = "../research/civilization_alignment_kernel_dashboard.html"
    civilization_meta_causality_rel = "../research/civilization_meta_causality_dashboard.html"
    civilization_causal_decision_rel = "../research/civilization_causal_decision_dashboard.html"
    civilization_multiagent_rel = "../research/civilization_multiagent_dashboard.html"
    civilization_autoexecutor_rel = "../research/civilization_autoexecutor_dashboard.html"
    civilization_autofeedback_rel = "../research/civilization_autofeedback_dashboard.html"
    civilization_adaptive_loop_rel = "../research/civilization_adaptive_loop_dashboard.html"
    civilization_structural_intelligence_rel = "../research/civilization_structural_intelligence_dashboard.html"
    civilization_structural_evolution_rel = "../research/civilization_structural_evolution_dashboard.html"
    civilization_structural_coherence_rel = "../research/civilization_structural_coherence_dashboard.html"
    civilization_structural_field_rel = "../research/civilization_structural_field_dashboard.html"
    civilization_behavioral_dynamics_rel = "../research/civilization_behavioral_dynamics_dashboard.html"
    civilization_behavior_evolution_feedback_rel = "../research/civilization_behavior_evolution_feedback_dashboard.html"
    civilization_mini_adapter_rel = "../research/civilization_mini_adapter_dashboard.html"
    civilization_mini_darwin_multifeedback_rel = "../research/civilization_mini_darwin_multifeedback_dashboard.html"
    parallel_civilizations_rel = "../research/parallel_civilizations_dashboard.html"
    civilization_diversity_coherence_rel = "../research/civilization_diversity_coherence_dashboard.html"
    civilization_external_constraints_rel = "../research/civilization_external_constraints_dashboard.html"
    civilization_internal_adaptation_rel = "../research/civilization_internal_adaptation_dashboard.html"
    civilization_mini_darwin_adaptive_rel = "../research/civilization_mini_darwin_adaptive_evolution_dashboard.html"
    civilization_multi_environment_rel = "../research/civilization_multi_environment_dashboard.html"
    civilization_environment_branching_rel = "../research/civilization_environment_branching_dashboard.html"
    civilization_environment_evolution_rel = "../research/civilization_environment_evolution_dashboard.html"
    civilization_environment_speciation_rel = "../research/civilization_environment_speciation_dashboard.html"
    civilization_clade_adaptation_rel = "../research/civilization_clade_adaptation_dashboard.html"
    civilization_clade_specialization_rel = "../research/civilization_clade_specialization_dashboard.html"
    civilization_clade_interaction_rel = "../research/civilization_clade_interaction_dashboard.html"
    civilization_clade_interaction_evolution_rel = "../research/civilization_clade_interaction_evolution_dashboard.html"
    civilization_co_evolution_rel = "../research/civilization_co_evolution_dashboard.html"
    civilization_co_evolution_field_rel = "../research/civilization_co_evolution_field_dashboard.html"
    civilization_field_consolidation_rel = "../research/civilization_field_consolidation_dashboard.html"
    civilization_tri_overlayer_integration_rel = "../research/civilization_tri_overlayer_integration_dashboard.html"
    html = render_html(
        api_rel=api_rel,
        math_rel=math_rel,
        behavior_rel=behavior_rel,
        correlation_rel=correlation_rel,
        persona_rel=persona_rel,
        concept_rel=concept_rel,
        causal_adoption_rel=causal_adoption_rel,
        hyper_rel=hyper_rel,
        lifecycle_rel=lifecycle_rel,
        evolution_tree_rel=evolution_tree_rel,
        health_rel=health_rel,
        anomaly_rel=anomaly_rel,
        stabilizer_rel=stabilizer_rel,
        daily_report_rel=daily_report_rel,
        reasoner_rel=reasoner_rel,
        rule_candidate_rel=rule_candidate_rel,
        rule_evolution_rel=rule_evolution_rel,
        map_viewer_rel=map_viewer_rel,
        civilization_dashboard_rel=civilization_dashboard_rel,
        attractor_dashboard_rel=attractor_dashboard_rel,
        zero_api_dashboard_rel=zero_api_dashboard_rel,
        mini_role_impact_dashboard_rel=mini_role_impact_dashboard_rel,
        kernel_revision_dashboard_rel=kernel_revision_dashboard_rel,
        kernel_longitudinal_dashboard_rel=kernel_longitudinal_dashboard_rel,
        scheduler_dashboard_rel=scheduler_dashboard_rel,
        parallel_mini_reinforcement_rel=parallel_mini_reinforcement_rel,
        civilization_policy_rel=civilization_policy_rel,
        civilization_correction_rel=civilization_correction_rel,
        civilization_evolution_rel=civilization_evolution_rel,
        civilization_meta_policy_rel=civilization_meta_policy_rel,
        civilization_knowledge_evolution_rel=civilization_knowledge_evolution_rel,
        insight_rel=insight_rel,
        insight_law_strength_rel=insight_law_strength_rel,
        insight_law_drift_rel=insight_law_drift_rel,
        concept_starmap_rel=concept_starmap_rel,
        insight_priority_rel=insight_priority_rel,
        insight_injection_rel=insight_injection_rel,
        insight_flow_rel=insight_flow_rel,
        insight_steering_rel=insight_steering_rel,
        structure_strategy_rel=structure_strategy_rel,
        step_learning_rel=step_learning_rel,
        civilization_index_rel=civilization_index_rel,
        civilization_stabilizer_rel=civilization_stabilizer_rel,
        civilization_lattice_rel=civilization_lattice_rel,
        civilization_forecast_rel=civilization_forecast_rel,
        civilization_navigation_rel=civilization_navigation_rel,
        civilization_actuator_rel=civilization_actuator_rel,
        civilization_autodrive_rel=civilization_autodrive_rel,
        civilization_judge_rel=civilization_judge_rel,
        civilization_metasupervisor_rel=civilization_metasupervisor_rel,
        civilization_metapolicy_rel=civilization_metapolicy_rel,
        civilization_policy_orchestrator_rel=civilization_policy_orchestrator_rel,
        civilization_alignment_kernel_rel=civilization_alignment_kernel_rel,
        civilization_meta_causality_rel=civilization_meta_causality_rel,
        civilization_causal_decision_rel=civilization_causal_decision_rel,
        civilization_multiagent_rel=civilization_multiagent_rel,
        civilization_autoexecutor_rel=civilization_autoexecutor_rel,
        civilization_autofeedback_rel=civilization_autofeedback_rel,
        civilization_adaptive_loop_rel=civilization_adaptive_loop_rel,
        civilization_structural_intelligence_rel=civilization_structural_intelligence_rel,
        civilization_structural_evolution_rel=civilization_structural_evolution_rel,
        civilization_structural_coherence_rel=civilization_structural_coherence_rel,
        civilization_structural_field_rel=civilization_structural_field_rel,
        civilization_behavioral_dynamics_rel=civilization_behavioral_dynamics_rel,
        civilization_behavior_evolution_feedback_rel=civilization_behavior_evolution_feedback_rel,
        civilization_mini_adapter_rel=civilization_mini_adapter_rel,
        civilization_mini_darwin_multifeedback_rel=civilization_mini_darwin_multifeedback_rel,
        parallel_civilizations_rel=parallel_civilizations_rel,
        civilization_diversity_coherence_rel=civilization_diversity_coherence_rel,
        civilization_external_constraints_rel=civilization_external_constraints_rel,
        civilization_internal_adaptation_rel=civilization_internal_adaptation_rel,
        civilization_mini_darwin_adaptive_rel=civilization_mini_darwin_adaptive_rel,
        civilization_multi_environment_rel=civilization_multi_environment_rel,
        civilization_environment_branching_rel=civilization_environment_branching_rel,
        civilization_environment_evolution_rel=civilization_environment_evolution_rel,
        civilization_environment_speciation_rel=civilization_environment_speciation_rel,
        civilization_clade_adaptation_rel=civilization_clade_adaptation_rel,
        civilization_clade_specialization_rel=civilization_clade_specialization_rel,
        civilization_clade_interaction_rel=civilization_clade_interaction_rel,
        civilization_clade_interaction_evolution_rel=civilization_clade_interaction_evolution_rel,
        civilization_co_evolution_rel=civilization_co_evolution_rel,
        civilization_co_evolution_field_rel=civilization_co_evolution_field_rel,
        civilization_field_consolidation_rel=civilization_field_consolidation_rel,
        civilization_tri_overlayer_integration_rel=civilization_tri_overlayer_integration_rel,
        api_meta=api_meta,
        math_meta=math_meta,
        behavior_meta=behavior_meta,
        correlation_meta=correlation_meta,
        persona_meta=persona_meta,
        concept_meta=concept_meta,
        causal_adoption_meta=causal_adoption_meta,
        hyper_meta=hyper_meta,
        lifecycle_meta=lifecycle_meta,
        evolution_tree_meta=evolution_tree_meta,
        health_meta=health_meta,
        anomaly_meta=anomaly_meta,
        stabilizer_meta=stabilizer_meta,
        daily_report_meta=daily_report_meta,
        reasoner_meta=reasoner_meta,
        rule_candidate_meta=rule_candidate_meta,
        rule_evolution_meta=rule_evolution_meta,
        map_viewer_meta=map_viewer_meta,
        civilization_dashboard_meta=civilization_dashboard_meta,
        attractor_dashboard_meta=attractor_dashboard_meta,
        zero_api_dashboard_meta=zero_api_dashboard_meta,
        mini_role_impact_dashboard_meta=mini_role_impact_dashboard_meta,
        kernel_revision_dashboard_meta=kernel_revision_dashboard_meta,
        kernel_longitudinal_dashboard_meta=kernel_longitudinal_dashboard_meta,
        scheduler_dashboard_meta=scheduler_dashboard_meta,
        parallel_mini_reinforcement_meta=parallel_mini_reinforcement_meta,
        civilization_policy_meta=civilization_policy_meta,
        civilization_correction_meta=civilization_correction_meta,
        civilization_evolution_meta=civilization_evolution_meta,
        civilization_meta_policy_meta=civilization_meta_policy_meta,
        civilization_knowledge_evolution_meta=civilization_knowledge_evolution_meta,
        insight_meta=insight_meta,
        insight_law_strength_meta=insight_law_strength_meta,
        insight_law_drift_meta=insight_law_drift_meta,
        concept_starmap_meta=concept_starmap_meta,
        insight_priority_meta=insight_priority_meta,
        insight_injection_meta=insight_injection_meta,
        insight_flow_meta=insight_flow_meta,
        insight_steering_meta=insight_steering_meta,
        structure_strategy_meta=structure_strategy_meta,
        step_learning_meta=step_learning_meta,
        civilization_index_meta=civilization_index_meta,
        civilization_stabilizer_meta=civilization_stabilizer_meta,
        civilization_lattice_meta=civilization_lattice_meta,
        civilization_forecast_meta=civilization_forecast_meta,
        civilization_navigation_meta=civilization_navigation_meta,
        civilization_actuator_meta=civilization_actuator_meta,
        civilization_autodrive_meta=civilization_autodrive_meta,
        civilization_judge_meta=civilization_judge_meta,
        civilization_metasupervisor_meta=civilization_metasupervisor_meta,
        civilization_metapolicy_meta=civilization_metapolicy_meta,
        civilization_policy_orchestrator_meta=civilization_policy_orchestrator_meta,
        civilization_alignment_kernel_meta=civilization_alignment_kernel_meta,
        civilization_meta_causality_meta=civilization_meta_causality_meta,
        civilization_causal_decision_meta=civilization_causal_decision_meta,
        civilization_multiagent_meta=civilization_multiagent_meta,
        civilization_autoexecutor_meta=civilization_autoexecutor_meta,
        civilization_autofeedback_meta=civilization_autofeedback_meta,
        civilization_adaptive_loop_meta=civilization_adaptive_loop_meta,
        civilization_structural_intelligence_meta=civilization_structural_intelligence_meta,
        civilization_structural_evolution_meta=civilization_structural_evolution_meta,
        civilization_structural_coherence_meta=civilization_structural_coherence_meta,
        civilization_structural_field_meta=civilization_structural_field_meta,
        civilization_behavioral_dynamics_meta=civilization_behavioral_dynamics_meta,
        civilization_behavior_evolution_feedback_meta=civilization_behavior_evolution_feedback_meta,
        civilization_mini_adapter_meta=civilization_mini_adapter_meta,
        civilization_mini_darwin_multifeedback_meta=civilization_mini_darwin_multifeedback_meta,
        parallel_civilizations_meta=parallel_civilizations_meta,
        civilization_diversity_coherence_meta=civilization_diversity_coherence_meta,
        civilization_external_constraints_meta=civilization_external_constraints_meta,
        civilization_internal_adaptation_meta=civilization_internal_adaptation_meta,
        civilization_mini_darwin_adaptive_meta=civilization_mini_darwin_adaptive_meta,
        civilization_multi_environment_meta=civilization_multi_environment_meta,
        civilization_environment_branching_meta=civilization_environment_branching_meta,
        civilization_environment_evolution_meta=civilization_environment_evolution_meta,
        civilization_environment_speciation_meta=civilization_environment_speciation_meta,
        civilization_clade_adaptation_meta=civilization_clade_adaptation_meta,
        civilization_clade_specialization_meta=civilization_clade_specialization_meta,
        civilization_clade_interaction_meta=civilization_clade_interaction_meta,
        civilization_clade_interaction_evolution_meta=civilization_clade_interaction_evolution_meta,
        civilization_co_evolution_meta=civilization_co_evolution_meta,
        civilization_co_evolution_field_meta=civilization_co_evolution_field_meta,
        civilization_field_consolidation_meta=civilization_field_consolidation_meta,
        civilization_tri_overlayer_integration_meta=civilization_tri_overlayer_integration_meta,
    )
    out_html.write_text(html, encoding="utf-8")

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "api_dashboard": {"path": str(api_path), **api_meta},
        "math_dashboard": {"path": str(math_path), **math_meta},
        "behavior_dashboard": {"path": str(behavior_path), **behavior_meta},
        "correlation_dashboard": {"path": str(correlation_path), **correlation_meta},
        "persona_dashboard": {"path": str(persona_path), **persona_meta},
        "concept_dashboard": {"path": str(concept_path), **concept_meta},
        "causal_adoption_dashboard": {"path": str(causal_adoption_path), **causal_adoption_meta},
        "hyper_dashboard": {"path": str(hyper_path), **hyper_meta},
        "lifecycle_dashboard": {"path": str(lifecycle_path), **lifecycle_meta},
        "evolution_tree_dashboard": {"path": str(evolution_tree_path), **evolution_tree_meta},
        "health_dashboard": {"path": str(health_path), **health_meta},
        "anomaly_dashboard": {"path": str(anomaly_path), **anomaly_meta},
        "stabilizer_dashboard": {"path": str(stabilizer_path), **stabilizer_meta},
        "daily_report": {"path": str(daily_report_path), **daily_report_meta},
        "reasoner_dashboard": {"path": str(reasoner_path), **reasoner_meta},
        "rule_candidate_dashboard": {"path": str(rule_candidate_path), **rule_candidate_meta},
        "rule_evolution_dashboard": {"path": str(rule_evolution_path), **rule_evolution_meta},
        "map_viewer_dashboard": {"path": str(map_viewer_path), **map_viewer_meta},
        "civilization_dashboard": {"path": str(civilization_dashboard_path), **civilization_dashboard_meta},
        "attractor_dashboard": {"path": str(attractor_dashboard_path), **attractor_dashboard_meta},
        "zero_api_dashboard": {"path": str(zero_api_dashboard_path), **zero_api_dashboard_meta},
        "mini_role_impact_dashboard": {"path": str(mini_role_impact_dashboard_path), **mini_role_impact_dashboard_meta},
        "kernel_revision_dashboard": {"path": str(kernel_revision_dashboard_path), **kernel_revision_dashboard_meta},
        "kernel_longitudinal_dashboard": {"path": str(kernel_longitudinal_dashboard_path), **kernel_longitudinal_dashboard_meta},
        "scheduler_dashboard": {"path": str(scheduler_dashboard_path), **scheduler_dashboard_meta},
        "parallel_mini_reinforcement_dashboard": {"path": str(parallel_mini_reinforcement_path), **parallel_mini_reinforcement_meta},
        "civilization_policy_dashboard": {"path": str(civilization_policy_path), **civilization_policy_meta},
        "civilization_correction_dashboard": {"path": str(civilization_correction_path), **civilization_correction_meta},
        "civilization_evolution_dashboard": {"path": str(civilization_evolution_path), **civilization_evolution_meta},
        "civilization_meta_policy_dashboard": {"path": str(civilization_meta_policy_path), **civilization_meta_policy_meta},
        "civilization_knowledge_evolution_dashboard": {
            "path": str(civilization_knowledge_evolution_path),
            **civilization_knowledge_evolution_meta,
        },
        "insight_dashboard": {"path": str(insight_path), **insight_meta},
        "insight_law_strength_dashboard": {"path": str(insight_law_strength_path), **insight_law_strength_meta},
        "insight_law_drift_dashboard": {"path": str(insight_law_drift_path), **insight_law_drift_meta},
        "concept_starmap_dashboard": {"path": str(concept_starmap_path), **concept_starmap_meta},
        "insight_priority_dashboard": {"path": str(insight_priority_path), **insight_priority_meta},
        "insight_injection_dashboard": {"path": str(insight_injection_path), **insight_injection_meta},
        "insight_flow_dashboard": {"path": str(insight_flow_path), **insight_flow_meta},
        "insight_steering_dashboard": {"path": str(insight_steering_path), **insight_steering_meta},
        "structure_strategy_dashboard": {
            "description": "StructureOS metrics, trends, correlations, strategy weights.",
            "files": [
                "no_stall/dashboard/structure_strategy_dashboard.html",
                "no_stall/dashboard/structure_strategy_dashboard.json",
            ],
            "path": str(structure_strategy_path),
            **structure_strategy_meta,
        },
        "structure_router": {
            "description": "Structure Strategy Router state, causes, confidence, and mode success trends.",
            "files": [
                "no_stall/dashboard/structure_strategy_dashboard.html",
                "no_stall/dashboard/structure_strategy_dashboard.json",
            ],
            "path": str(structure_strategy_path),
            **structure_strategy_meta,
        },
        "step_learning_dashboard": {
            "description": "StepFiller Learning Metrics & Improvements",
            "files": [
                "no_stall/dashboard/step_learning_dashboard.html",
                "no_stall/dashboard/step_learning_dashboard.json",
            ],
            "path": str(step_learning_path),
            **step_learning_meta,
        },
        "step_structure_correlation": {
            "description": "Cross-layer correlation between Step Learning, Router and Structure Strategy",
            "files": ["no_stall/dashboard/step_learning_dashboard.json"],
            "path": str(step_learning_path),
            **step_learning_meta,
        },
        "civilization_index_dashboard": {"path": str(civilization_index_path), **civilization_index_meta},
        "civilization_stabilizer_dashboard": {"path": str(civilization_stabilizer_path), **civilization_stabilizer_meta},
        "civilization_lattice_dashboard": {"path": str(civilization_lattice_path), **civilization_lattice_meta},
        "civilization_forecast_dashboard": {"path": str(civilization_forecast_path), **civilization_forecast_meta},
        "civilization_navigation_dashboard": {"path": str(civilization_navigation_path), **civilization_navigation_meta},
        "civilization_actuator_dashboard": {"path": str(civilization_actuator_path), **civilization_actuator_meta},
        "civilization_autodrive_dashboard": {"path": str(civilization_autodrive_path), **civilization_autodrive_meta},
        "civilization_judge_dashboard": {"path": str(civilization_judge_path), **civilization_judge_meta},
        "civilization_metasupervisor_dashboard": {"path": str(civilization_metasupervisor_path), **civilization_metasupervisor_meta},
        "civilization_metapolicy_dashboard": {"path": str(civilization_metapolicy_path), **civilization_metapolicy_meta},
        "civilization_policy_orchestrator_dashboard": {"path": str(civilization_policy_orchestrator_path), **civilization_policy_orchestrator_meta},
        "civilization_alignment_kernel_dashboard": {"path": str(civilization_alignment_kernel_path), **civilization_alignment_kernel_meta},
        "civilization_meta_causality_dashboard": {"path": str(civilization_meta_causality_path), **civilization_meta_causality_meta},
        "civilization_causal_decision_dashboard": {"path": str(civilization_causal_decision_path), **civilization_causal_decision_meta},
        "civilization_multiagent_dashboard": {"path": str(civilization_multiagent_path), **civilization_multiagent_meta},
        "civilization_autoexecutor_dashboard": {"path": str(civilization_autoexecutor_path), **civilization_autoexecutor_meta},
        "civilization_autofeedback_dashboard": {"path": str(civilization_autofeedback_path), **civilization_autofeedback_meta},
        "civilization_adaptive_loop_dashboard": {"path": str(civilization_adaptive_loop_path), **civilization_adaptive_loop_meta},
        "civilization_structural_intelligence_dashboard": {"path": str(civilization_structural_intelligence_path), **civilization_structural_intelligence_meta},
        "civilization_structural_evolution_dashboard": {"path": str(civilization_structural_evolution_path), **civilization_structural_evolution_meta},
        "civilization_structural_coherence_dashboard": {"path": str(civilization_structural_coherence_path), **civilization_structural_coherence_meta},
        "civilization_structural_field_dashboard": {"path": str(civilization_structural_field_path), **civilization_structural_field_meta},
        "civilization_behavioral_dynamics_dashboard": {"path": str(civilization_behavioral_dynamics_path), **civilization_behavioral_dynamics_meta},
        "civilization_behavior_evolution_feedback_dashboard": {"path": str(civilization_behavior_evolution_feedback_path), **civilization_behavior_evolution_feedback_meta},
        "civilization_mini_adapter_dashboard": {"path": str(civilization_mini_adapter_path), **civilization_mini_adapter_meta},
        "civilization_mini_darwin_multifeedback_dashboard": {"path": str(civilization_mini_darwin_multifeedback_path), **civilization_mini_darwin_multifeedback_meta},
        "parallel_civilizations_dashboard": {"path": str(parallel_civilizations_path), **parallel_civilizations_meta},
        "civilization_diversity_coherence_dashboard": {"path": str(civilization_diversity_coherence_path), **civilization_diversity_coherence_meta},
        "civilization_external_constraints_dashboard": {"path": str(civilization_external_constraints_path), **civilization_external_constraints_meta},
        "civilization_internal_adaptation_dashboard": {"path": str(civilization_internal_adaptation_path), **civilization_internal_adaptation_meta},
        "civilization_mini_darwin_adaptive_dashboard": {"path": str(civilization_mini_darwin_adaptive_path), **civilization_mini_darwin_adaptive_meta},
        "civilization_multi_environment_dashboard": {"path": str(civilization_multi_environment_path), **civilization_multi_environment_meta},
        "civilization_environment_branching_dashboard": {"path": str(civilization_environment_branching_path), **civilization_environment_branching_meta},
        "civilization_environment_evolution_dashboard": {"path": str(civilization_environment_evolution_path), **civilization_environment_evolution_meta},
        "civilization_environment_speciation_dashboard": {"path": str(civilization_environment_speciation_path), **civilization_environment_speciation_meta},
        "civilization_clade_adaptation_dashboard": {"path": str(civilization_clade_adaptation_path), **civilization_clade_adaptation_meta},
        "civilization_clade_specialization_dashboard": {"path": str(civilization_clade_specialization_path), **civilization_clade_specialization_meta},
        "civilization_clade_interaction_dashboard": {"path": str(civilization_clade_interaction_path), **civilization_clade_interaction_meta},
        "civilization_clade_interaction_evolution_dashboard": {"path": str(civilization_clade_interaction_evolution_path), **civilization_clade_interaction_evolution_meta},
        "civilization_co_evolution_dashboard": {"path": str(civilization_co_evolution_path), **civilization_co_evolution_meta},
        "civilization_co_evolution_field_dashboard": {"path": str(civilization_co_evolution_field_path), **civilization_co_evolution_field_meta},
        "civilization_field_consolidation_dashboard": {"path": str(civilization_field_consolidation_path), **civilization_field_consolidation_meta},
        "civilization_tri_overlayer_integration_dashboard": {"path": str(civilization_tri_overlayer_integration_path), **civilization_tri_overlayer_integration_meta},
        "research_center_html": str(out_html),
    }
    out_meta.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"research_center_html={out_html}")
    print(f"research_center_meta={out_meta}")


if __name__ == "__main__":
    main()
