# ===============================================
# Civilization Mini/Darwin Adaptive Evolution Pipeline (55th line)
# Steps:
#   1) compute adaptive evolution engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$InternalAdaptationJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$ExternalConstraintsJson = "no_stall/research/civilization_external_constraints.json",
    [string]$MiniAdapterJson = "no_stall/research/civilization_mini_adapter.json",
    [string]$MultiFeedbackJson = "no_stall/research/civilization_multifeedback.json",
    [string]$ParallelCoreJson = "no_stall/research/parallel_civilizations.json",
    [string]$OutputJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution.json",
    [string]$SummaryJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_mini_darwin_adaptive_evolution_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_mini_darwin_adaptive_evolution_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_mini_darwin_adaptive_$ts.log"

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

Invoke-Step "Mini/Darwin Adaptive 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_mini_darwin_adaptive_evolution_engine `
        --internal-adaptation-json $InternalAdaptationJson `
        --external-constraints-json $ExternalConstraintsJson `
        --mini-adapter-json $MiniAdapterJson `
        --multifeedback-json $MultiFeedbackJson `
        --parallel-core-json $ParallelCoreJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Mini/Darwin Adaptive 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_mini_darwin_adaptive_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Mini/Darwin Adaptive 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-mini-darwin-adaptive-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Mini/Darwin Adaptive Evolution Pipeline Finished ==="
Write-Host "civilization_mini_darwin_adaptive_log=$logFile"

