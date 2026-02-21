# ===============================================
# Civilization Navigation Pipeline (29th line)
# Steps:
#   1) compute navigation plan
#   2) build navigation dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationStabilizerProfileJson = "no_stall/research/civilization_stabilizer_profile.json",
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$InsightPriorityRankedJsonl = "no_stall/research/insight_priority_ranked.jsonl",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$NavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$NavigationNodesJson = "no_stall/research/civilization_navigation_nodes.json",
    [string]$NavigationSummaryJson = "no_stall/research/civilization_navigation_summary.json",
    [string]$NavigationDashboardHtml = "no_stall/research/civilization_navigation_dashboard.html",
    [string]$NavigationDashboardJson = "no_stall/research/civilization_navigation_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "navigation_$ts.log"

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

Invoke-Step "Navigation 1/3 Compute navigation plan" {
    python -m no_stall_ai.no_stall.research.civilization_navigation_engine `
        --civilization-forecast-json $CivilizationForecastJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-stabilizer-profile-json $CivilizationStabilizerProfileJson `
        --civilization-index-json $CivilizationIndexJson `
        --insight-priority-ranked-jsonl $InsightPriorityRankedJsonl `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --output-navigation-json $NavigationJson `
        --output-nodes-json $NavigationNodesJson `
        --output-summary-json $NavigationSummaryJson
}

Invoke-Step "Navigation 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_navigation_dashboard `
        --navigation-json $NavigationJson `
        --nodes-json $NavigationNodesJson `
        --summary-json $NavigationSummaryJson `
        --output-html $NavigationDashboardHtml `
        --output-dashboard-json $NavigationDashboardJson
}

Invoke-Step "Navigation 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-navigation-dashboard $NavigationDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Navigation Pipeline Finished ==="
Write-Host "navigation_log=$logFile"

