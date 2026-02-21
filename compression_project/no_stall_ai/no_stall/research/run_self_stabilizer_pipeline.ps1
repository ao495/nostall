# ===============================================
# Self-Stabilizer Pipeline (14th line)
# Steps:
#   1) self_stabilizer
#   2) build_stabilizer_dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$AnomalyReport = "no_stall/research/anomaly_report.json",
    [string]$DriftForecast = "no_stall/research/drift_forecast.json",
    [string]$LineageConfig = "no_stall/config/driver_lineage_config.json",
    [string]$MutationConfig = "no_stall/config/mutation_control.json",
    [string]$ActionsJson = "no_stall/research/stabilizer_actions.json",
    [string]$EventsJsonl = "no_stall/research/stabilizer_events.jsonl",
    [string]$DashboardHtml = "no_stall/research/stabilizer_dashboard.html",
    [string]$DashboardJson = "no_stall/research/stabilizer_dashboard_data.json",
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

Invoke-Step "Stabilizer 1/3 Apply stabilization" {
    python -m no_stall_ai.no_stall.research.self_stabilizer `
        --anomaly-report $AnomalyReport `
        --drift-forecast $DriftForecast `
        --lineage-config $LineageConfig `
        --mutation-config $MutationConfig `
        --out-actions $ActionsJson `
        --out-events $EventsJsonl
}

Invoke-Step "Stabilizer 2/3 Build stabilizer dashboard" {
    python -m no_stall_ai.no_stall.research.build_stabilizer_dashboard `
        --actions-json $ActionsJson `
        --events-jsonl $EventsJsonl `
        --output-html $DashboardHtml `
        --output-json $DashboardJson
}

Invoke-Step "Stabilizer 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --stabilizer-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Self-Stabilizer Pipeline Finished ==="

