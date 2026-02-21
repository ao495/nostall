# ===============================================
# Correlation Research Pipeline (Week4-A)
# Steps:
#   1. Analyze cross-line correlations
#   2. Build correlation dashboard
#   3. Build research center
# ===============================================

param(
    [string]$ApiJsonl = "no_stall/ab_test/ab_output.jsonl",
    [string]$MathJsonl = "no_stall/mini_math/mini_math_results.jsonl",
    [string]$BehaviorJsonl = "no_stall/mini_behavior/mini_behavior_log.jsonl",
    [string]$CorrelationReport = "no_stall/research/correlation_report.json",
    [string]$CorrelationDashboardHtml = "no_stall/research/correlation_dashboard.html",
    [string]$CorrelationDashboardJson = "no_stall/research/correlation_data.json",
    [string]$JoinMode = "outer",
    [double]$MinAbsPearson = 0.4,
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

Invoke-Step "Correlation 1/3 Analyze correlations" {
    python -m no_stall_ai.no_stall.research.correlation_analyzer `
        --api-jsonl $ApiJsonl `
        --math-jsonl $MathJsonl `
        --behavior-jsonl $BehaviorJsonl `
        --join-mode $JoinMode `
        --min-abs-pearson $MinAbsPearson `
        --output $CorrelationReport
}

Invoke-Step "Correlation 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_correlation_dashboard `
        --report $CorrelationReport `
        --output-html $CorrelationDashboardHtml `
        --output-json $CorrelationDashboardJson
}

Invoke-Step "Correlation 3/3 Build research center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --correlation-dashboard $CorrelationDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Correlation Pipeline Finished ==="

