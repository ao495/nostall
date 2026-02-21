# ===============================================
# Civilization Environment Evolution Pipeline (58th line)
# Steps:
#   1) compute environment evolution engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$MultiEnvironmentJson = "no_stall/research/civilization_multi_environment.json",
    [string]$EnvironmentBranchingJson = "no_stall/research/civilization_environment_branching.json",
    [string]$InternalAdaptationJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$MiniDarwinAdaptiveJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution.json",
    [string]$ExternalConstraintsJson = "no_stall/research/civilization_external_constraints.json",
    [string]$OutputJson = "no_stall/research/civilization_environment_evolution.json",
    [string]$SummaryJson = "no_stall/research/civilization_environment_evolution_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_environment_evolution_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_environment_evolution_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_environment_evolution_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_environment_evolution_$ts.log"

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

Invoke-Step "Environment Evolution 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_environment_evolution_engine `
        --multi-environment-json $MultiEnvironmentJson `
        --environment-branching-json $EnvironmentBranchingJson `
        --internal-adaptation-json $InternalAdaptationJson `
        --mini-darwin-adaptive-json $MiniDarwinAdaptiveJson `
        --external-constraints-json $ExternalConstraintsJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Environment Evolution 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_environment_evolution_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Environment Evolution 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-environment-evolution-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Environment Evolution Pipeline Finished ==="
Write-Host "civilization_environment_evolution_log=$logFile"

