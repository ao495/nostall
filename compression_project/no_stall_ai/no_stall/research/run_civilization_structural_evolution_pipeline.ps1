# ===============================================
# Civilization Structural-Evolution Pipeline (44th line)
# Steps:
#   1) compute structural evolution
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralIntelligenceJson = "no_stall/research/civilization_structural_intelligence.json",
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationCausalDecisionJson = "no_stall/research/civilization_causal_decision.json",
    [string]$CivilizationMultiAgentOutputJson = "no_stall/research/civilization_multiagent_output.json",
    [string]$CivilizationAutoExecutorOutputJson = "no_stall/research/civilization_autoexecutor_output.json",
    [string]$CivilizationAdaptiveLoopOutputJson = "no_stall/research/civilization_adaptive_loop_output.json",
    [string]$StructuralEvolutionJson = "no_stall/research/civilization_structural_evolution.json",
    [string]$StructuralEvolutionActionsJson = "no_stall/research/civilization_structural_evolution_actions.json",
    [string]$StructuralEvolutionSummaryJson = "no_stall/research/civilization_structural_evolution_summary.json",
    [string]$StructuralEvolutionDashboardHtml = "no_stall/research/civilization_structural_evolution_dashboard.html",
    [string]$StructuralEvolutionDashboardJson = "no_stall/research/civilization_structural_evolution_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "structural_evolution_$ts.log"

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

Invoke-Step "Structural-Evolution 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_structural_evolution_engine `
        --civilization-structural-intelligence-json $CivilizationStructuralIntelligenceJson `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-causal-decision-json $CivilizationCausalDecisionJson `
        --civilization-multiagent-output-json $CivilizationMultiAgentOutputJson `
        --civilization-autoexecutor-output-json $CivilizationAutoExecutorOutputJson `
        --civilization-adaptive-loop-output-json $CivilizationAdaptiveLoopOutputJson `
        --output-json $StructuralEvolutionJson `
        --output-actions-json $StructuralEvolutionActionsJson `
        --output-summary-json $StructuralEvolutionSummaryJson
}

Invoke-Step "Structural-Evolution 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_structural_evolution_dashboard `
        --core-json $StructuralEvolutionJson `
        --actions-json $StructuralEvolutionActionsJson `
        --summary-json $StructuralEvolutionSummaryJson `
        --output-html $StructuralEvolutionDashboardHtml `
        --output-dashboard-json $StructuralEvolutionDashboardJson
}

Invoke-Step "Structural-Evolution 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-structural-evolution-dashboard $StructuralEvolutionDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Structural-Evolution Pipeline Finished ==="
Write-Host "structural_evolution_log=$logFile"

