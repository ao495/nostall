# ===============================================
# Structure Weight Analysis Pipeline (v0.3)
# Steps:
#   1) structure_weight_analysis
#   2) build_structure_strategy_dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ScanRoot = "nostall_os/parallel_logs",
    [string]$OutJson = "no_stall/reports/structure_weight_correlation.json",
    [string]$OutText = "no_stall/reports/structure_weight_correlation.txt",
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

Invoke-Step "StructureAutotune 1/3 Analyze structure weights" {
    python -m no_stall_ai.no_stall.analysis.structure_weight_analysis `
        --scan-root $ScanRoot `
        --out-json $OutJson `
        --out-text $OutText
}

Invoke-Step "StructureAutotune 2/3 Build structure strategy dashboard" {
    python -m no_stall_ai.no_stall.dashboard.build_structure_strategy_dashboard `
        --log-root $ScanRoot `
        --out-html $DashboardHtml `
        --out-json $DashboardJson
}

Invoke-Step "StructureAutotune 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --structure-strategy-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Structure Weight Analysis Pipeline Finished ==="
