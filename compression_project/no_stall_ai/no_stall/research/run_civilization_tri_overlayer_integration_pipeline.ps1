# ===============================================
# Civilization Tri-Overlayer Integration Pipeline (67th line)
# Steps:
#   1) compute tri-overlayer integration engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$FieldConsolidationJson = "no_stall/research/civilization_field_consolidation.json",
    [string]$CoEvolutionFieldJson = "no_stall/research/civilization_co_evolution_field.json",
    [string]$CoEvolutionJson = "no_stall/research/civilization_co_evolution.json",
    [string]$CladeSpecializationJson = "no_stall/research/civilization_clade_specialization.json",
    [string]$CladeInteractionEvolutionJson = "no_stall/research/civilization_clade_interaction_evolution.json",
    [string]$MiniDarwinAdaptiveJson = "no_stall/research/civilization_mini_darwin_adaptive_evolution.json",
    [string]$InternalAdaptationJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$OutputJson = "no_stall/research/civilization_tri_overlayer_integration.json",
    [string]$SummaryJson = "no_stall/research/civilization_tri_overlayer_integration_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_tri_overlayer_integration_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_tri_overlayer_integration_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_tri_overlayer_integration_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_tri_overlayer_integration_$ts.log"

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

Invoke-Step "Tri-Overlayer Integration 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_tri_overlayer_integration_engine `
        --field-consolidation-json $FieldConsolidationJson `
        --co-evolution-field-json $CoEvolutionFieldJson `
        --co-evolution-json $CoEvolutionJson `
        --clade-specialization-json $CladeSpecializationJson `
        --clade-interaction-evolution-json $CladeInteractionEvolutionJson `
        --mini-darwin-adaptive-json $MiniDarwinAdaptiveJson `
        --internal-adaptation-json $InternalAdaptationJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Tri-Overlayer Integration 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_tri_overlayer_integration_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Tri-Overlayer Integration 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-tri-overlayer-integration-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Tri-Overlayer Integration Pipeline Finished ==="
Write-Host "civilization_tri_overlayer_integration_log=$logFile"


