# ===============================================
# Civilization Actuator Pipeline (30th line)
# Steps:
#   1) compute actuator output
#   2) build actuator dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$InsightInjectionSummaryJson = "no_stall/research/generated_insights_summary.json",
    [string]$ActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$ActuatorHistoryJsonl = "no_stall/research/civilization_actuator_history.jsonl",
    [string]$ActuatorSummaryJson = "no_stall/research/civilization_actuator_summary.json",
    [string]$ActuatorDashboardHtml = "no_stall/research/civilization_actuator_dashboard.html",
    [string]$ActuatorDashboardJson = "no_stall/research/civilization_actuator_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "actuator_$ts.log"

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

Invoke-Step "Actuator 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_actuator_engine `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-index-json $CivilizationIndexJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --insight-injection-summary-json $InsightInjectionSummaryJson `
        --output-json $ActuatorOutputJson `
        --history-jsonl $ActuatorHistoryJsonl `
        --summary-json $ActuatorSummaryJson
}

Invoke-Step "Actuator 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_actuator_dashboard `
        --output-json $ActuatorOutputJson `
        --summary-json $ActuatorSummaryJson `
        --output-html $ActuatorDashboardHtml `
        --output-dashboard-json $ActuatorDashboardJson
}

Invoke-Step "Actuator 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-actuator-dashboard $ActuatorDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Actuator Pipeline Finished ==="
Write-Host "actuator_log=$logFile"

