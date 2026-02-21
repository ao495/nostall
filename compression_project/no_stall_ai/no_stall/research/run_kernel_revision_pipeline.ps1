# ===============================================
# Kernel Revision Pipeline
# Steps:
#   1) build kernel_revision_candidates.json
#   2) build kernel_revision_dashboard.html
#   3) refresh research center
# ===============================================

param(
    [string]$ZeroApiStatsJson = "no_stall/map_kernel/zero_api_daily_stats.json",
    [string]$KernelStatePath = "no_stall/map_kernel/map_kernel_state.json",
    [string]$CandidatesJson = "no_stall/map_kernel/kernel_revision_candidates.json",
    [string]$DecisionJson = "no_stall/map_kernel/kernel_revision_decision.json",
    [string]$ApplyResultJson = "no_stall/map_kernel/kernel_revision_apply_result.json",
    [string]$DashboardHtml = "no_stall/map_kernel/kernel_revision_dashboard.html",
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

Invoke-Step "KernelRevision 1/3 Build candidates" {
    python -m no_stall_ai.no_stall.map_kernel.law_revision_engine `
      --zero-api-stats $ZeroApiStatsJson `
      --state-path $KernelStatePath `
      --output-json $CandidatesJson
}

Invoke-Step "KernelRevision 2/4 Guard decision" {
    python -m no_stall_ai.no_stall.map_kernel.law_revision_guard `
      --kernel-state-path $KernelStatePath `
      --stats-path $ZeroApiStatsJson `
      --candidates-path $CandidatesJson `
      --output-json $DecisionJson
}

Invoke-Step "KernelRevision 3/5 Apply approved revision" {
    python -m no_stall_ai.no_stall.map_kernel.law_revision_applier `
      --kernel-state-path $KernelStatePath `
      --candidates-path $CandidatesJson `
      --decision-path $DecisionJson `
      --output-state-path $KernelStatePath `
      --apply-result-path $ApplyResultJson
}

Invoke-Step "KernelRevision 4/5 Build dashboard" {
    python -m no_stall_ai.no_stall.map_kernel.build_kernel_revision_dashboard `
      --candidates-json $CandidatesJson `
      --stats-json $ZeroApiStatsJson `
      --decision-json $DecisionJson `
      --apply-result-json $ApplyResultJson `
      --output-html $DashboardHtml
}

Invoke-Step "KernelRevision 5/5 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
      --kernel-revision-dashboard $DashboardHtml `
      --output-html $ResearchCenterHtml `
      --output-meta $ResearchCenterMeta
}

Write-Host "=== Kernel Revision Pipeline Finished ==="

