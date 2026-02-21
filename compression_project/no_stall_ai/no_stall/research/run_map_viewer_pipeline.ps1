# ===============================================
# Map Viewer Pipeline
# Steps:
#   1) build map_viewer_data.json from map_state.json (build_map_viewer.py)
#   2) refresh research center (build_research_center.py)
# ===============================================

param(
    [string]$MapBuilder = "nostall_os/map_layer/build_map_viewer.py",
    [string]$MapDashboardHtml = "nostall_os/map_layer/map_viewer.html",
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

Invoke-Step "MapViewer 1/2 Build data" {
    python $MapBuilder
}

Invoke-Step "MapViewer 2/2 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
      --map-viewer-dashboard $MapDashboardHtml `
      --output-html $ResearchCenterHtml `
      --output-meta $ResearchCenterMeta
}

Write-Host "=== Map Viewer Pipeline Finished ==="


