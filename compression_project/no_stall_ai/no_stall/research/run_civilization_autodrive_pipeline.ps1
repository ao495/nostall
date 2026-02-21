# ===============================================
# Civilization Auto-Drive Pipeline (31st line)
# Steps:
#   1) compute auto-drive output
#   2) build auto-drive dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$InsightInjectionSummaryJson = "no_stall/research/generated_insights_summary.json",
    [string]$AutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$AutoDriveSummaryJson = "no_stall/research/civilization_autodrive_summary.json",
    [string]$AutoDriveHistoryJsonl = "no_stall/research/civilization_autodrive_history.jsonl",
    [string]$AutoDriveDashboardHtml = "no_stall/research/civilization_autodrive_dashboard.html",
    [string]$AutoDriveDashboardJson = "no_stall/research/civilization_autodrive_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "autodrive_$ts.log"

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

Invoke-Step "AutoDrive 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_autodrive_engine `
        --civilization-index-json $CivilizationIndexJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-forecast-json $CivilizationForecastJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --insight-injection-summary-json $InsightInjectionSummaryJson `
        --history-jsonl $AutoDriveHistoryJsonl `
        --output-json $AutoDriveOutputJson `
        --output-summary-json $AutoDriveSummaryJson
}

Invoke-Step "AutoDrive 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_autodrive_dashboard `
        --output-json $AutoDriveOutputJson `
        --summary-json $AutoDriveSummaryJson `
        --output-html $AutoDriveDashboardHtml `
        --output-dashboard-json $AutoDriveDashboardJson
}

Invoke-Step "AutoDrive 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-autodrive-dashboard $AutoDriveDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Auto-Drive Pipeline Finished ==="
Write-Host "autodrive_log=$logFile"

