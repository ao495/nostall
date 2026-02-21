# ===============================================
# Civilization Behavior->Evolution Feedback Pipeline (48th line)
# Steps:
#   1) compute behavior->evolution feedback
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$CivilizationBehavioralDynamicsJson = "no_stall/research/civilization_behavioral_dynamics.json",
    [string]$CivilizationBehavioralDynamicsSummaryJson = "no_stall/research/civilization_behavioral_dynamics_summary.json",
    [string]$CivilizationStructuralCoherenceJson = "no_stall/research/civilization_structural_coherence.json",
    [string]$CivilizationStructuralEvolutionJson = "no_stall/research/civilization_structural_evolution.json",
    [string]$BehaviorEvolutionFeedbackJson = "no_stall/research/civilization_behavior_evolution_feedback.json",
    [string]$BehaviorEvolutionFeedbackActionsJson = "no_stall/research/civilization_behavior_evolution_feedback_actions.json",
    [string]$BehaviorEvolutionFeedbackSummaryJson = "no_stall/research/civilization_behavior_evolution_feedback_summary.json",
    [string]$BehaviorEvolutionFeedbackHistoryJsonl = "no_stall/research/civilization_behavior_evolution_feedback_history.jsonl",
    [string]$BehaviorEvolutionFeedbackDashboardHtml = "no_stall/research/civilization_behavior_evolution_feedback_dashboard.html",
    [string]$BehaviorEvolutionFeedbackDashboardJson = "no_stall/research/civilization_behavior_evolution_feedback_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "behavior_evolution_feedback_$ts.log"

function Invoke-Step {
    param(
        [string]$Title,
        [scriptblock]$Body
    )
    Write-Host "=== $Title ==="
    & $Body 2>&1 | Tee-Object -FilePath $logFile -Append
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step "Behavior->Evolution Feedback 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_behavior_evolution_feedback_engine `
        --civilization-structural-field-json $CivilizationStructuralFieldJson `
        --civilization-behavioral-dynamics-json $CivilizationBehavioralDynamicsJson `
        --civilization-behavioral-dynamics-summary-json $CivilizationBehavioralDynamicsSummaryJson `
        --civilization-structural-coherence-json $CivilizationStructuralCoherenceJson `
        --civilization-structural-evolution-json $CivilizationStructuralEvolutionJson `
        --output-json $BehaviorEvolutionFeedbackJson `
        --output-actions-json $BehaviorEvolutionFeedbackActionsJson `
        --output-summary-json $BehaviorEvolutionFeedbackSummaryJson `
        --history-jsonl $BehaviorEvolutionFeedbackHistoryJsonl
}

Invoke-Step "Behavior->Evolution Feedback 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_behavior_evolution_feedback_dashboard `
        --core-json $BehaviorEvolutionFeedbackJson `
        --actions-json $BehaviorEvolutionFeedbackActionsJson `
        --summary-json $BehaviorEvolutionFeedbackSummaryJson `
        --history-jsonl $BehaviorEvolutionFeedbackHistoryJsonl `
        --output-html $BehaviorEvolutionFeedbackDashboardHtml `
        --output-dashboard-json $BehaviorEvolutionFeedbackDashboardJson
}

Invoke-Step "Behavior->Evolution Feedback 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-behavior-evolution-feedback-dashboard $BehaviorEvolutionFeedbackDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Behavior->Evolution Feedback Pipeline Finished ==="
Write-Host "behavior_evolution_feedback_log=$logFile"

