# ===============================================
# Civilization Multi-Environment Simulation Pipeline (56th line)
# Steps:
#   1) compute multi-environment engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$AdaptiveEvolutionJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution.json",
    [string]$ExternalConstraintsJson = "no_stall/research/civilization_external_constraints.json",
    [string]$ParallelCoreJson = "no_stall/research/parallel_civilizations.json",
    [string]$DiversityCoherenceJson = "no_stall/research/civilization_diversity_coherence.json",
    [int]$MaxEnvironments = 4,
    [string]$OutputJson = "no_stall/research/civilization_multi_environment.json",
    [string]$SummaryJson = "no_stall/research/civilization_multi_environment_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_multi_environment_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_multi_environment_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_multi_environment_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_multi_environment_$ts.log"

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

Invoke-Step "Multi-Environment 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_multi_environment_engine `
        --adaptive-evolution-json $AdaptiveEvolutionJson `
        --external-constraints-json $ExternalConstraintsJson `
        --parallel-core-json $ParallelCoreJson `
        --diversity-coherence-json $DiversityCoherenceJson `
        --max-environments $MaxEnvironments `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Multi-Environment 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_multi_environment_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Multi-Environment 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-multi-environment-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Multi-Environment Simulation Pipeline Finished ==="
Write-Host "civilization_multi_environment_log=$logFile"

