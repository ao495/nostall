# ===============================================
# Reasoner Daily Report Pipeline
# Steps:
#   1) build_reasoner_daily_report (build_reasoner_daily_report.py)
#   2) refresh research center (build_research_center.py)
# ===============================================

param(
    [int]$Days = 1,
    [string]$Date = "",
    [string]$OutputJson = "no_stall/research/reasoner_daily_report.json",
    [string]$OutputHtml = "no_stall/research/reasoner_daily_report.html",
    [string]$OutputDataJson = "no_stall/research/reasoner_daily_report_data.json",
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

Invoke-Step "ReasonerDaily 1/2 Build report" {
    $dateArg = @()
    if (-not [string]::IsNullOrWhiteSpace($Date)) {
        $dateArg = @("--date", $Date)
    }
    python -m no_stall_ai.no_stall.research.build_reasoner_daily_report `
        --days $Days `
        @dateArg `
        --output-json $OutputJson `
        --output-html $OutputHtml `
        --output-data-json $OutputDataJson
}

Invoke-Step "ReasonerDaily 2/2 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --reasoner-dashboard $OutputHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Reasoner Daily Report Pipeline Finished ==="


