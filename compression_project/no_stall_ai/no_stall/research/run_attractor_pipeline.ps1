# ===============================================
# Attractor Dashboard Pipeline
# Steps:
#   1) build attractor dashboard (html/json)
#   2) refresh research center
# ===============================================

param(
    [string]$StatePath = "no_stall/map_kernel/attractor_state.json",
    [string]$AttractorDashboardHtml = "no_stall/map_kernel/attractor_dashboard.html",
    [string]$AttractorDashboardData = "no_stall/map_kernel/attractor_dashboard_data.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Invoke-Step {
    param([string]$Title, [scriptblock]$Body)
    Write-Host "=== $Title ==="
    & $Body
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step "Attractor 1/2 Build dashboard" {
    python -m no_stall_ai.no_stall.map_kernel.build_attractor_dashboard `
      --state-path $StatePath `
      --output-html $AttractorDashboardHtml `
      --output-data $AttractorDashboardData
}

Invoke-Step "Attractor 2/2 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
      --attractor-dashboard $AttractorDashboardHtml `
      --output-html $ResearchCenterHtml `
      --output-meta $ResearchCenterMeta
}

Write-Host "=== Attractor Pipeline Finished ==="


