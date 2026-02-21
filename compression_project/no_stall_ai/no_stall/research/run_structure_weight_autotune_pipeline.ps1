# ===============================================
# Structure Weight Autotune Apply Pipeline (v0.3)
# Steps:
#   1) structure_weight_autotune --apply
#   2) rebuild structure strategy dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$AnalysisJson = "no_stall/reports/structure_weight_correlation.json",
    [string]$Modes = "no_stall/config/structure_modes.json",
    [string]$UpdateLog = "nostall_os/strategy_logs/structure_weight_updates.jsonl",
    [string]$ScanRoot = "nostall_os/parallel_logs",
    [string]$DashboardHtml = "no_stall/dashboard/structure_strategy_dashboard.html",
    [string]$DashboardJson = "no_stall/dashboard/structure_strategy_dashboard.json",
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

Invoke-Step "StructureAutotuneApply 1/3 Apply recommended weights" {
    python -m no_stall_ai.no_stall.strategy.structure_weight_autotune `
        --analysis-json $AnalysisJson `
        --modes $Modes `
        --update-log $UpdateLog `
        --apply
}

Invoke-Step "StructureAutotuneApply 2/3 Rebuild structure strategy dashboard" {
    python -m no_stall_ai.no_stall.dashboard.build_structure_strategy_dashboard `
        --log-root $ScanRoot `
        --out-html $DashboardHtml `
        --out-json $DashboardJson
}

Invoke-Step "StructureAutotuneApply 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --structure-strategy-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Structure Weight Autotune Apply Pipeline Finished ==="
