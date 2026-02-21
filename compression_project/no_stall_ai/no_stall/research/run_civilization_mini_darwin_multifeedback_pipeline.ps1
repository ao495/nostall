# ===============================================
# Civilization Mini-Darwin Multi-Feedback Pipeline (50th line)
# Steps:
#   1) compute multi-feedback processor
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$CivilizationBehavioralDynamicsJson = "no_stall/research/civilization_behavioral_dynamics.json",
    [string]$CivilizationBehaviorEvolutionFeedbackJson = "no_stall/research/civilization_behavior_evolution_feedback.json",
    [string]$CivilizationMiniAdapterJson = "no_stall/research/civilization_mini_adapter.json",
    [string]$DarwinSourceJson = "no_stall/research/darwin_feedback_state.json",
    [string]$MultiFeedbackJson = "no_stall/research/civilization_multifeedback.json",
    [string]$MultiFeedbackSummaryJson = "no_stall/research/civilization_multifeedback_summary.json",
    [string]$MultiFeedbackHistoryJsonl = "no_stall/research/civilization_multifeedback_history.jsonl",
    [string]$MultiFeedbackDashboardHtml = "no_stall/research/civilization_mini_darwin_multifeedback_dashboard.html",
    [string]$MultiFeedbackDashboardJson = "no_stall/research/civilization_mini_darwin_multifeedback_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "mini_darwin_multifeedback_$ts.log"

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

Invoke-Step "Multi-Feedback 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_mini_darwin_multifeedback_processor `
        --civilization-structural-field-json $CivilizationStructuralFieldJson `
        --civilization-behavioral-dynamics-json $CivilizationBehavioralDynamicsJson `
        --civilization-behavior-evolution-feedback-json $CivilizationBehaviorEvolutionFeedbackJson `
        --civilization-mini-adapter-json $CivilizationMiniAdapterJson `
        --darwin-source-json $DarwinSourceJson `
        --output-json $MultiFeedbackJson `
        --output-summary-json $MultiFeedbackSummaryJson `
        --history-jsonl $MultiFeedbackHistoryJsonl
}

Invoke-Step "Multi-Feedback 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_mini_darwin_multifeedback_dashboard `
        --core-json $MultiFeedbackJson `
        --summary-json $MultiFeedbackSummaryJson `
        --history-jsonl $MultiFeedbackHistoryJsonl `
        --output-html $MultiFeedbackDashboardHtml `
        --output-dashboard-json $MultiFeedbackDashboardJson
}

Invoke-Step "Multi-Feedback 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-mini-darwin-multifeedback-dashboard $MultiFeedbackDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Mini-Darwin Multi-Feedback Pipeline Finished ==="
Write-Host "mini_darwin_multifeedback_log=$logFile"

