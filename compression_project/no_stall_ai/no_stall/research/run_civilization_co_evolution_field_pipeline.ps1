# ===============================================
# Civilization Co-Evolution Field Pipeline (65th line)
# Steps:
#   1) compute co-evolution field engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CladeInteractionEvolutionJson = "no_stall/research/civilization_clade_interaction_evolution.json",
    [string]$CoEvolutionJson = "no_stall/research/civilization_co_evolution.json",
    [string]$CladeSpecializationJson = "no_stall/research/civilization_clade_specialization.json",
    [string]$CladeAdaptationJson = "no_stall/research/civilization_clade_adaptation.json",
    [string]$EnvironmentEvolutionJson = "no_stall/research/civilization_environment_evolution.json",
    [string]$InternalAdaptationJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$OutputJson = "no_stall/research/civilization_co_evolution_field.json",
    [string]$SummaryJson = "no_stall/research/civilization_co_evolution_field_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_co_evolution_field_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_co_evolution_field_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_co_evolution_field_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_co_evolution_field_$ts.log"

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

Invoke-Step "Co-Evolution Field 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_co_evolution_field_engine `
        --clade-interaction-evolution-json $CladeInteractionEvolutionJson `
        --co-evolution-json $CoEvolutionJson `
        --clade-specialization-json $CladeSpecializationJson `
        --clade-adaptation-json $CladeAdaptationJson `
        --environment-evolution-json $EnvironmentEvolutionJson `
        --internal-adaptation-json $InternalAdaptationJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Co-Evolution Field 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_co_evolution_field_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Co-Evolution Field 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-co-evolution-field-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Co-Evolution Field Pipeline Finished ==="
Write-Host "civilization_co_evolution_field_log=$logFile"


