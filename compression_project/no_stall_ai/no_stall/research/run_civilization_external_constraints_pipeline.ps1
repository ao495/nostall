# ===============================================
# Civilization External Constraints Pipeline (53rd line)
# Steps:
#   1) compute external constraints engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ParallelCoreJson = "no_stall/research/parallel_civilizations.json",
    [string]$DiversityCoherenceJson = "no_stall/research/civilization_diversity_coherence.json",
    [string]$MultiFeedbackJson = "no_stall/research/civilization_multifeedback.json",
    [string]$MiniAdapterJson = "no_stall/research/civilization_mini_adapter.json",
    [string]$ConstraintsConfigJson = "no_stall/research/external_constraints_profile.json",
    [string]$OutputJson = "no_stall/research/civilization_external_constraints.json",
    [string]$SummaryJson = "no_stall/research/civilization_external_constraints_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_external_constraints_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_external_constraints_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_external_constraints_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_external_constraints_$ts.log"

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

Invoke-Step "External Constraints 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_external_constraints_engine `
        --parallel-core-json $ParallelCoreJson `
        --diversity-coherence-json $DiversityCoherenceJson `
        --multifeedback-json $MultiFeedbackJson `
        --mini-adapter-json $MiniAdapterJson `
        --constraints-config-json $ConstraintsConfigJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "External Constraints 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_external_constraints_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "External Constraints 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-external-constraints-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization External Constraints Pipeline Finished ==="
Write-Host "civilization_external_constraints_log=$logFile"

