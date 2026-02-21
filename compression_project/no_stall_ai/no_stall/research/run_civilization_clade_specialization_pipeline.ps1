# ===============================================
# Civilization Clade Specialization Pipeline (61st line)
# Steps:
#   1) compute clade specialization engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CladeAdaptationJson = "no_stall/research/civilization_clade_adaptation.json",
    [string]$EnvironmentSpeciationJson = "no_stall/research/civilization_environment_speciation.json",
    [string]$EnvironmentEvolutionJson = "no_stall/research/civilization_environment_evolution.json",
    [string]$MiniDarwinAdaptiveJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution.json",
    [string]$InternalAdaptationJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$ExternalConstraintsJson = "no_stall/research/civilization_external_constraints.json",
    [string]$OutputJson = "no_stall/research/civilization_clade_specialization.json",
    [string]$SummaryJson = "no_stall/research/civilization_clade_specialization_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_clade_specialization_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_clade_specialization_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_clade_specialization_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_clade_specialization_$ts.log"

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

Invoke-Step "Clade Specialization 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_clade_specialization_engine `
        --clade-adaptation-json $CladeAdaptationJson `
        --environment-speciation-json $EnvironmentSpeciationJson `
        --environment-evolution-json $EnvironmentEvolutionJson `
        --mini-darwin-adaptive-json $MiniDarwinAdaptiveJson `
        --internal-adaptation-json $InternalAdaptationJson `
        --external-constraints-json $ExternalConstraintsJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Clade Specialization 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_clade_specialization_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Clade Specialization 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-clade-specialization-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Clade Specialization Pipeline Finished ==="
Write-Host "civilization_clade_specialization_log=$logFile"

