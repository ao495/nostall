# ===============================================
# Health Pipeline (12th line)
# Steps:
#   1) health_checker
#   2) build_health_dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$HealthJson = "no_stall/research/health_report.json",
    [string]$HealthHtml = "no_stall/research/health_report.html",
    [string]$HealthEvents = "no_stall/research/health_events.jsonl",
    [string]$HealthDashboardHtml = "no_stall/research/health_dashboard.html",
    [string]$HealthDashboardJson = "no_stall/research/health_dashboard_data.json",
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

Invoke-Step "Health 1/3 Build health report" {
    python -m no_stall_ai.no_stall.research.health_checker `
        --output-json $HealthJson `
        --output-html $HealthHtml `
        --events-jsonl $HealthEvents
}

Invoke-Step "Health 2/3 Build health dashboard" {
    python -m no_stall_ai.no_stall.research.build_health_dashboard `
        --input-jsonl $HealthEvents `
        --output-html $HealthDashboardHtml `
        --output-json $HealthDashboardJson
}

Invoke-Step "Health 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --health-dashboard $HealthDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Health Pipeline Finished ==="

