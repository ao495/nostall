# ===============================================
# Civilization Field Consolidation Pipeline (66th line)
# Steps:
#   1) compute field consolidation engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CoEvolutionFieldJson = "no_stall/research/civilization_co_evolution_field.json",
    [string]$CoEvolutionJson = "no_stall/research/civilization_co_evolution.json",
    [string]$CladeInteractionEvolutionJson = "no_stall/research/civilization_clade_interaction_evolution.json",
    [string]$CladeSpecializationJson = "no_stall/research/civilization_clade_specialization.json",
    [string]$InternalAdaptationJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$OutputJson = "no_stall/research/civilization_field_consolidation.json",
    [string]$SummaryJson = "no_stall/research/civilization_field_consolidation_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_field_consolidation_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_field_consolidation_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_field_consolidation_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_field_consolidation_$ts.log"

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

Invoke-Step "Field Consolidation 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_field_consolidation_engine `
        --co-evolution-field-json $CoEvolutionFieldJson `
        --co-evolution-json $CoEvolutionJson `
        --clade-interaction-evolution-json $CladeInteractionEvolutionJson `
        --clade-specialization-json $CladeSpecializationJson `
        --internal-adaptation-json $InternalAdaptationJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Field Consolidation 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_field_consolidation_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Field Consolidation 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-field-consolidation-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Field Consolidation Pipeline Finished ==="
Write-Host "civilization_field_consolidation_log=$logFile"


