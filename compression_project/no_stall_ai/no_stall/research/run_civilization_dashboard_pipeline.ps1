# ===============================================
# Civilization Dashboard Pipeline
# Steps:
#   1) build_civilization_dashboard
#   2) refresh research center
# ===============================================

param(
    [string]$MapViewerData = "nostall_os/map_layer/map_viewer_data.json",
    [string]$ReasonerData = "no_stall/research/reasoner_daily_report_data.json",
    [string]$OutputJson = "no_stall/research/civilization_dashboard_data.json",
    [string]$OutputHtml = "no_stall/research/civilization_dashboard.html",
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

Invoke-Step "CivilizationDashboard 1/2 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_dashboard `
        --map-viewer-data $MapViewerData `
        --reasoner-data $ReasonerData `
        --output-json $OutputJson `
        --output-html $OutputHtml
}

Invoke-Step "CivilizationDashboard 2/2 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-dashboard $OutputHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Dashboard Pipeline Finished ==="


