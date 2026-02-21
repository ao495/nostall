# ===============================================
# Civilization Forecast Pipeline (28th line)
# Steps:
#   1) compute forecast
#   2) build forecast dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationIndexHistoryJsonl = "no_stall/research/civilization_index_history.jsonl",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$ConceptStarmapSummaryJson = "no_stall/research/concept_starmap_summary.json",
    [string]$ForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$ForecastDashboardHtml = "no_stall/research/civilization_forecast_dashboard.html",
    [string]$ForecastSummaryJson = "no_stall/research/civilization_forecast_summary.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Invoke-Step {
    param(
        [string]$Title,
        [scriptblock]$Body
    )
    Write-Host "=== $Title ==="
    & $Body
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step "Forecast 1/3 Compute forecast" {
    python -m no_stall_ai.no_stall.research.civilization_forecast_engine `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-index-history-jsonl $CivilizationIndexHistoryJsonl `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --concept-starmap-summary-json $ConceptStarmapSummaryJson `
        --output-json $ForecastJson
}

Invoke-Step "Forecast 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_forecast_dashboard `
        --forecast-json $ForecastJson `
        --output-html $ForecastDashboardHtml `
        --output-summary-json $ForecastSummaryJson
}

Invoke-Step "Forecast 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-forecast-dashboard $ForecastDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Forecast Pipeline Finished ==="

