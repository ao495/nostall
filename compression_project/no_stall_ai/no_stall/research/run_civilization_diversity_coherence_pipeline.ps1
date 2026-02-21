# ===============================================
# Civilization Diversity & Coherence Pipeline (52nd line)
# Steps:
#   1) compute diversity/coherence regulator
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ParallelCoreJson = "no_stall/research/parallel_civilizations.json",
    [string]$ParallelSummaryJson = "no_stall/research/parallel_civilizations_summary.json",
    [string]$StructuralCoherenceJson = "no_stall/research/civilization_structural_coherence.json",
    [string]$StructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$MultiFeedbackJson = "no_stall/research/civilization_multifeedback.json",
    [string]$RegulatorJson = "no_stall/research/civilization_diversity_coherence.json",
    [string]$RegulatorActionsJson = "no_stall/research/civilization_diversity_coherence_actions.json",
    [string]$RegulatorSummaryJson = "no_stall/research/civilization_diversity_coherence_summary.json",
    [string]$RegulatorHistoryJsonl = "no_stall/research/civilization_diversity_coherence_history.jsonl",
    [string]$RegulatorDashboardHtml = "no_stall/research/civilization_diversity_coherence_dashboard.html",
    [string]$RegulatorDashboardJson = "no_stall/research/civilization_diversity_coherence_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_diversity_coherence_$ts.log"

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

Invoke-Step "Diversity/Coherence 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_diversity_coherence_regulator `
        --parallel-core-json $ParallelCoreJson `
        --parallel-summary-json $ParallelSummaryJson `
        --structural-coherence-json $StructuralCoherenceJson `
        --structural-field-json $StructuralFieldJson `
        --multifeedback-json $MultiFeedbackJson `
        --output-json $RegulatorJson `
        --actions-json $RegulatorActionsJson `
        --summary-json $RegulatorSummaryJson `
        --history-jsonl $RegulatorHistoryJsonl
}

Invoke-Step "Diversity/Coherence 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_diversity_coherence_dashboard `
        --core-json $RegulatorJson `
        --summary-json $RegulatorSummaryJson `
        --history-jsonl $RegulatorHistoryJsonl `
        --output-html $RegulatorDashboardHtml `
        --output-dashboard-json $RegulatorDashboardJson
}

Invoke-Step "Diversity/Coherence 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-diversity-coherence-dashboard $RegulatorDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Diversity/Coherence Pipeline Finished ==="
Write-Host "civilization_diversity_coherence_log=$logFile"

