# ===============================================
# Daily Research Report Pipeline (15th line)
# Steps:
#   1) build_daily_research_report
#   2) refresh research center
# ===============================================

param(
    [string]$OutputJson = "no_stall/research/daily_research_report.json",
    [string]$OutputHtml = "no_stall/research/daily_research_report.html",
    [string]$OutputDataJson = "no_stall/research/daily_research_report_data.json",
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

Invoke-Step "DailyReport 1/2 Build report" {
    python -m no_stall_ai.no_stall.research.build_daily_research_report `
        --output-json $OutputJson `
        --output-html $OutputHtml `
        --output-data-json $OutputDataJson
}

Invoke-Step "DailyReport 2/2 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --daily-report-dashboard $OutputHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Daily Research Report Pipeline Finished ==="

