# ===============================================
# Anomaly/Drift Pipeline (13th line)
# Steps:
#   1) anomaly_detector
#   2) drift_predictor
#   3) build_anomaly_dashboard
#   4) refresh research center
# ===============================================

param(
    [string]$HealthReport = "no_stall/research/health_report.json",
    [string]$HealthEvents = "no_stall/research/health_events.jsonl",
    [string]$LifecycleData = "no_stall/research/law_lifecycle_data.json",
    [string]$HyperSummary = "no_stall/research/hyper_summary.json",
    [string]$AnomalyReport = "no_stall/research/anomaly_report.json",
    [string]$AnomalyEvents = "no_stall/research/anomaly_events.jsonl",
    [string]$AnomalyHeatmap = "no_stall/research/anomaly_heatmap.json",
    [string]$DriftForecast = "no_stall/research/drift_forecast.json",
    [string]$AnomalyDashboardHtml = "no_stall/research/anomaly_dashboard.html",
    [string]$AnomalyDashboardJson = "no_stall/research/anomaly_dashboard_data.json",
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

Invoke-Step "Anomaly 1/4 Detect anomaly" {
    python -m no_stall_ai.no_stall.research.anomaly_detector `
        --health-report $HealthReport `
        --health-events $HealthEvents `
        --lifecycle-data $LifecycleData `
        --hyper-summary $HyperSummary `
        --out-json $AnomalyReport `
        --out-events $AnomalyEvents `
        --out-heatmap $AnomalyHeatmap
}

Invoke-Step "Anomaly 2/4 Predict drift" {
    python -m no_stall_ai.no_stall.research.drift_predictor `
        --health-events $HealthEvents `
        --anomaly-report $AnomalyReport `
        --out-json $DriftForecast
}

Invoke-Step "Anomaly 3/4 Build anomaly dashboard" {
    python -m no_stall_ai.no_stall.research.build_anomaly_dashboard `
        --anomaly-report $AnomalyReport `
        --drift-forecast $DriftForecast `
        --anomaly-events $AnomalyEvents `
        --output-html $AnomalyDashboardHtml `
        --output-json $AnomalyDashboardJson
}

Invoke-Step "Anomaly 4/4 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --anomaly-dashboard $AnomalyDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Anomaly Pipeline Finished ==="

