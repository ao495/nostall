# ===============================================
# Civilization Environment Branching Pipeline (57th line)
# Steps:
#   1) compute branching engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$MultiEnvironmentJson = "no_stall/research/civilization_multi_environment.json",
    [string]$AdaptiveEvolutionJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution.json",
    [string]$ExternalConstraintsJson = "no_stall/research/civilization_external_constraints.json",
    [string]$ParallelCoreJson = "no_stall/research/parallel_civilizations.json",
    [int]$MaxBranches = 4,
    [string]$OutputJson = "no_stall/research/civilization_environment_branching.json",
    [string]$SummaryJson = "no_stall/research/civilization_environment_branching_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_environment_branching_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_environment_branching_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_environment_branching_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_environment_branching_$ts.log"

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

Invoke-Step "Environment Branching 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_environment_branching_engine `
        --multi-environment-json $MultiEnvironmentJson `
        --adaptive-evolution-json $AdaptiveEvolutionJson `
        --external-constraints-json $ExternalConstraintsJson `
        --parallel-core-json $ParallelCoreJson `
        --max-branches $MaxBranches `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Environment Branching 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_environment_branching_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Environment Branching 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-environment-branching-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Environment Branching Pipeline Finished ==="
Write-Host "civilization_environment_branching_log=$logFile"

