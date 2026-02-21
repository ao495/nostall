# ===============================================
# Insight Pipeline (16th line)
# Steps:
#   1) insight_synthesizer
#   2) build_insight_dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$DailyReport = "no_stall/research/daily_research_report.json",
    [string]$StabilizerActions = "no_stall/research/stabilizer_actions.json",
    [string]$DriftForecast = "no_stall/research/drift_forecast.json",
    [string]$AnomalyReport = "no_stall/research/anomaly_report.json",
    [string]$HyperSummary = "no_stall/research/hyper_summary.json",
    [string]$InsightsJson = "no_stall/research/insights.json",
    [string]$InsightsJsonl = "no_stall/research/insights.jsonl",
    [string]$InsightSummary = "no_stall/research/insight_summary.txt",
    [string]$InsightDashboardHtml = "no_stall/research/insight_dashboard.html",
    [string]$InsightDashboardJson = "no_stall/research/insight_dashboard_data.json",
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

Invoke-Step "Insight 1/3 Synthesize insights" {
    python -m no_stall_ai.no_stall.research.insight_synthesizer `
        --daily $DailyReport `
        --stabilizer $StabilizerActions `
        --drift $DriftForecast `
        --anomaly $AnomalyReport `
        --hyper $HyperSummary `
        --out-json $InsightsJson `
        --out-jsonl $InsightsJsonl `
        --out-summary $InsightSummary
}

Invoke-Step "Insight 2/3 Build insight dashboard" {
    python -m no_stall_ai.no_stall.research.build_insight_dashboard `
        --insight-json $InsightsJson `
        --insight-summary $InsightSummary `
        --output-html $InsightDashboardHtml `
        --output-json $InsightDashboardJson
}

Invoke-Step "Insight 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --insight-dashboard $InsightDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Insight Pipeline Finished ==="

