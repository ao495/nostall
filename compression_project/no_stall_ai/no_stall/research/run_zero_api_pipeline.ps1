# ===============================================
# Zero-API Daily Pipeline
# Steps:
#   1) build zero_api_daily_stats.json
#   2) build zero_api_dashboard.html
#   3) refresh research center
# ===============================================

param(
    [string]$KernelLogPath = "no_stall/map_kernel/map_kernel_log.jsonl",
    [string]$KernelStatePath = "no_stall/map_kernel/map_kernel_state.json",
    [string]$DailyStatsJson = "no_stall/map_kernel/zero_api_daily_stats.json",
    [string]$DashboardHtml = "no_stall/map_kernel/zero_api_dashboard.html",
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

Invoke-Step "ZeroAPI 1/3 Build daily stats" {
    python -m no_stall_ai.no_stall.map_kernel.build_zero_api_daily_stats `
      --log-path $KernelLogPath `
      --state-path $KernelStatePath `
      --output-json $DailyStatsJson
}

Invoke-Step "ZeroAPI 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.map_kernel.build_zero_api_dashboard `
      --stats-json $DailyStatsJson `
      --output-html $DashboardHtml
}

Invoke-Step "ZeroAPI 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
      --zero-api-dashboard $DashboardHtml `
      --output-html $ResearchCenterHtml `
      --output-meta $ResearchCenterMeta
}

Write-Host "=== Zero-API Pipeline Finished ==="


