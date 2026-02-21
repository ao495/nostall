# ===============================================
# Kernel Longitudinal (C9) Pipeline
# Steps:
#   1) build kernel_longitudinal_stats.json
#   2) build kernel_longitudinal_dashboard.html
#   3) refresh research center
# ===============================================

param(
    [string]$KernelStatePath = "no_stall/map_kernel/map_kernel_state.json",
    [string]$ZeroApiDailyPath = "no_stall/map_kernel/zero_api_daily_stats.json",
    [string]$ReasonerDailyPath = "no_stall/research/reasoner_daily_report.json",
    [string]$RoleImpactPath = "no_stall/map_kernel/mini_role_impact_data.json",
    [string]$RevisionDecisionPath = "no_stall/map_kernel/kernel_revision_decision.json",
    [string]$RevisionApplyPath = "no_stall/map_kernel/kernel_revision_apply_result.json",
    [string]$AttractorDataPath = "no_stall/map_kernel/attractor_dashboard_data.json",
    [string]$HistoryPath = "no_stall/map_kernel/kernel_longitudinal_history.jsonl",
    [string]$StatsJson = "no_stall/map_kernel/kernel_longitudinal_stats.json",
    [string]$DashboardHtml = "no_stall/map_kernel/kernel_longitudinal_dashboard.html",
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

Invoke-Step "KernelLongitudinal 1/3 Build stats" {
    python -m no_stall_ai.no_stall.map_kernel.build_kernel_longitudinal_stats `
      --kernel-state-path $KernelStatePath `
      --zero-api-daily-path $ZeroApiDailyPath `
      --reasoner-daily-path $ReasonerDailyPath `
      --role-impact-path $RoleImpactPath `
      --revision-decision-path $RevisionDecisionPath `
      --revision-apply-path $RevisionApplyPath `
      --attractor-data-path $AttractorDataPath `
      --history-path $HistoryPath `
      --output-json $StatsJson `
      --window-days 7
}

Invoke-Step "KernelLongitudinal 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.map_kernel.build_kernel_longitudinal_dashboard `
      --stats-json $StatsJson `
      --output-html $DashboardHtml
}

Invoke-Step "KernelLongitudinal 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
      --kernel-longitudinal-dashboard $DashboardHtml `
      --output-html $ResearchCenterHtml `
      --output-meta $ResearchCenterMeta
}

Write-Host "=== Kernel Longitudinal Pipeline Finished ==="

