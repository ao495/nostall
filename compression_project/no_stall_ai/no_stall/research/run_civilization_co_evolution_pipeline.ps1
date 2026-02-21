# ===============================================
# Civilization Co-Evolution Pipeline (64th line)
# Steps:
#   1) compute co-evolution engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CladeInteractionEvolutionJson = "no_stall/research/civilization_clade_interaction_evolution.json",
    [string]$CladeSpecializationJson = "no_stall/research/civilization_clade_specialization.json",
    [string]$CladeAdaptationJson = "no_stall/research/civilization_clade_adaptation.json",
    [string]$MiniDarwinAdaptiveEvolutionJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution.json",
    [string]$InternalAdaptationJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$EnvironmentEvolutionJson = "no_stall/research/civilization_environment_evolution.json",
    [string]$ExternalConstraintsJson = "no_stall/research/civilization_external_constraints.json",
    [string]$OutputJson = "no_stall/research/civilization_co_evolution.json",
    [string]$SummaryJson = "no_stall/research/civilization_co_evolution_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_co_evolution_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_co_evolution_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_co_evolution_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_co_evolution_$ts.log"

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

Invoke-Step "Co-Evolution 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_co_evolution_engine `
        --clade-interaction-evolution-json $CladeInteractionEvolutionJson `
        --clade-specialization-json $CladeSpecializationJson `
        --clade-adaptation-json $CladeAdaptationJson `
        --mini-darwin-adaptive-evolution-json $MiniDarwinAdaptiveEvolutionJson `
        --internal-adaptation-json $InternalAdaptationJson `
        --environment-evolution-json $EnvironmentEvolutionJson `
        --external-constraints-json $ExternalConstraintsJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Co-Evolution 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_co_evolution_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Co-Evolution 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-co-evolution-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Co-Evolution Pipeline Finished ==="
Write-Host "civilization_co_evolution_log=$logFile"


