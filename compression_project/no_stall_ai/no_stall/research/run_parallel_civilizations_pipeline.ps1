# ===============================================
# Parallel Civilizations Pipeline (51st line)
# Steps:
#   1) compute parallel civilizations processor
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$CivilizationBehaviorEvolutionFeedbackJson = "no_stall/research/civilization_behavior_evolution_feedback.json",
    [string]$CivilizationMiniAdapterJson = "no_stall/research/civilization_mini_adapter.json",
    [string]$CivilizationMultiFeedbackJson = "no_stall/research/civilization_multifeedback.json",
    [string]$DarwinSourceJson = "no_stall/research/darwin_feedback_state.json",
    [int]$NumCivilizations = 3,
    [string]$ParallelCivilizationsJson = "no_stall/research/parallel_civilizations.json",
    [string]$ParallelCivilizationsSummaryJson = "no_stall/research/parallel_civilizations_summary.json",
    [string]$ParallelCivilizationsHistoryJsonl = "no_stall/research/parallel_civilizations_history.jsonl",
    [string]$ParallelCivilizationsDashboardHtml = "no_stall/research/parallel_civilizations_dashboard.html",
    [string]$ParallelCivilizationsDashboardJson = "no_stall/research/parallel_civilizations_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "parallel_civilizations_$ts.log"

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

Invoke-Step "Parallel Civilizations 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_parallel_processor `
        --civilization-structural-field-json $CivilizationStructuralFieldJson `
        --civilization-behavior-evolution-feedback-json $CivilizationBehaviorEvolutionFeedbackJson `
        --civilization-mini-adapter-json $CivilizationMiniAdapterJson `
        --civilization-multifeedback-json $CivilizationMultiFeedbackJson `
        --darwin-source-json $DarwinSourceJson `
        --num-civilizations $NumCivilizations `
        --output-json $ParallelCivilizationsJson `
        --output-summary-json $ParallelCivilizationsSummaryJson `
        --history-jsonl $ParallelCivilizationsHistoryJsonl
}

Invoke-Step "Parallel Civilizations 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_parallel_civilizations_dashboard `
        --core-json $ParallelCivilizationsJson `
        --summary-json $ParallelCivilizationsSummaryJson `
        --history-jsonl $ParallelCivilizationsHistoryJsonl `
        --output-html $ParallelCivilizationsDashboardHtml `
        --output-dashboard-json $ParallelCivilizationsDashboardJson
}

Invoke-Step "Parallel Civilizations 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --parallel-civilizations-dashboard $ParallelCivilizationsDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Parallel Civilizations Pipeline Finished ==="
Write-Host "parallel_civilizations_log=$logFile"

