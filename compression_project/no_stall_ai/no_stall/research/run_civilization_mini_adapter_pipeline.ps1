# ===============================================
# Civilization Mini Adapter Pipeline (49th line)
# Steps:
#   1) compute civilization->mini adapter
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$CivilizationBehavioralDynamicsJson = "no_stall/research/civilization_behavioral_dynamics.json",
    [string]$CivilizationBehaviorEvolutionFeedbackJson = "no_stall/research/civilization_behavior_evolution_feedback.json",
    [string]$CivilizationBehaviorEvolutionFeedbackSummaryJson = "no_stall/research/civilization_behavior_evolution_feedback_summary.json",
    [string]$MiniSourceJson = "no_stall/research/mini_ecosystem_state.json",
    [string]$MiniAdapterJson = "no_stall/research/civilization_mini_adapter.json",
    [string]$MiniAdapterSummaryJson = "no_stall/research/civilization_mini_adapter_summary.json",
    [string]$MiniAdapterHistoryJsonl = "no_stall/research/civilization_mini_adapter_history.jsonl",
    [string]$MiniAdapterDashboardHtml = "no_stall/research/civilization_mini_adapter_dashboard.html",
    [string]$MiniAdapterDashboardJson = "no_stall/research/civilization_mini_adapter_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "mini_adapter_$ts.log"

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

Invoke-Step "Mini Adapter 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_mini_civilization_adapter `
        --civilization-structural-field-json $CivilizationStructuralFieldJson `
        --civilization-behavioral-dynamics-json $CivilizationBehavioralDynamicsJson `
        --civilization-behavior-evolution-feedback-json $CivilizationBehaviorEvolutionFeedbackJson `
        --civilization-behavior-evolution-feedback-summary-json $CivilizationBehaviorEvolutionFeedbackSummaryJson `
        --mini-source-json $MiniSourceJson `
        --output-json $MiniAdapterJson `
        --output-summary-json $MiniAdapterSummaryJson `
        --history-jsonl $MiniAdapterHistoryJsonl
}

Invoke-Step "Mini Adapter 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_mini_adapter_dashboard `
        --core-json $MiniAdapterJson `
        --summary-json $MiniAdapterSummaryJson `
        --history-jsonl $MiniAdapterHistoryJsonl `
        --output-html $MiniAdapterDashboardHtml `
        --output-dashboard-json $MiniAdapterDashboardJson
}

Invoke-Step "Mini Adapter 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-mini-adapter-dashboard $MiniAdapterDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Mini Adapter Pipeline Finished ==="
Write-Host "mini_adapter_log=$logFile"

