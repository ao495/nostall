# ===============================================
# Mini Role Impact Dashboard Pipeline
# Steps:
#   1) build mini role impact data
#   2) build role-weighted law adjustments (B4)
#   3) build mini role impact dashboard
#   4) refresh research center
# ===============================================

param(
    [string]$KernelLogPath = "no_stall/map_kernel/map_kernel_log.jsonl",
    [string]$RoleImpactData = "no_stall/map_kernel/mini_role_impact_data.json",
    [string]$KernelStatePath = "no_stall/map_kernel/map_kernel_state.json",
    [string]$RoleWeightAdjustments = "no_stall/map_kernel/kernel_role_weight_adjustments.json",
    [string]$RoleImpactDashboard = "no_stall/map_kernel/mini_role_impact_dashboard.html",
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

Invoke-Step "MiniRoleImpact 1/3 Build impact data" {
    python -m no_stall_ai.no_stall.map_kernel.mini_role_impact_engine `
      --log-path $KernelLogPath `
      --output-json $RoleImpactData
}

Invoke-Step "MiniRoleImpact 2/4 Build role-weighted law adjustments" {
    python -m no_stall_ai.no_stall.map_kernel.role_weight_revision_engine `
      --role-impact-json $RoleImpactData `
      --state-path $KernelStatePath `
      --output-json $RoleWeightAdjustments
}

Invoke-Step "MiniRoleImpact 3/4 Build dashboard" {
    python -m no_stall_ai.no_stall.map_kernel.build_mini_role_impact_dashboard `
      --data-json $RoleImpactData `
      --adjustments-json $RoleWeightAdjustments `
      --output-html $RoleImpactDashboard
}

Invoke-Step "MiniRoleImpact 4/4 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
      --mini-role-impact-dashboard $RoleImpactDashboard `
      --output-html $ResearchCenterHtml `
      --output-meta $ResearchCenterMeta
}

Write-Host "=== Mini Role Impact Pipeline Finished ==="

