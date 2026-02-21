# ===============================================
# Insight Law Strength Pipeline (18th line)
# Steps:
#   1) evaluate insight law strength
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$InputJsonl = "no_stall/research/insight_law_candidates.jsonl",
    [string]$StrengthJsonl = "no_stall/research/insight_law_strength.jsonl",
    [string]$StrengthJson = "no_stall/research/insight_law_strength.json",
    [string]$DashboardHtml = "no_stall/research/insight_law_strength_dashboard.html",
    [string]$DashboardJson = "no_stall/research/insight_law_strength_dashboard_data.json",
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

Invoke-Step "InsightStrength 1/3 Evaluate law strength" {
    python -m no_stall_ai.no_stall.research.insight_law_strength_evaluator `
        --input-jsonl $InputJsonl `
        --out-jsonl $StrengthJsonl `
        --out-json $StrengthJson
}

Invoke-Step "InsightStrength 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_insight_law_strength_dashboard `
        --input-json $StrengthJson `
        --input-jsonl $StrengthJsonl `
        --output-html $DashboardHtml `
        --output-json $DashboardJson
}

Invoke-Step "InsightStrength 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --insight-law-strength-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Insight Law Strength Pipeline Finished ==="

