# ===============================================
# Civilization Environment Speciation Pipeline (59th line)
# Steps:
#   1) compute environment speciation engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$EnvironmentEvolutionJson = "no_stall/research/civilization_environment_evolution.json",
    [string]$EnvironmentBranchingJson = "no_stall/research/civilization_environment_branching.json",
    [string]$MultiEnvironmentJson = "no_stall/research/civilization_multi_environment.json",
    [string]$OutputJson = "no_stall/research/civilization_environment_speciation.json",
    [string]$SummaryJson = "no_stall/research/civilization_environment_speciation_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_environment_speciation_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_environment_speciation_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_environment_speciation_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_environment_speciation_$ts.log"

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

Invoke-Step "Environment Speciation 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_environment_speciation_engine `
        --environment-evolution-json $EnvironmentEvolutionJson `
        --environment-branching-json $EnvironmentBranchingJson `
        --multi-environment-json $MultiEnvironmentJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Environment Speciation 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_environment_speciation_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Environment Speciation 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-environment-speciation-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Environment Speciation Pipeline Finished ==="
Write-Host "civilization_environment_speciation_log=$logFile"

