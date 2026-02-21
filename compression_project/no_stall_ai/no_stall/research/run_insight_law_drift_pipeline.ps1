# ===============================================
# Insight Law Drift Pipeline (19th line)
# Steps:
#   1) monitor insight law drift
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$StrengthJsonl = "no_stall/research/insight_law_strength.jsonl",
    [string]$TrackerJson = "nostall_os/state/law_application_tracker.json",
    [string]$HistoryJsonl = "no_stall/research/law_drift_history.jsonl",
    [string]$SummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$RetiredJsonl = "no_stall/research/law_drift_retired.jsonl",
    [string]$DashboardHtml = "no_stall/research/insight_law_drift_dashboard.html",
    [string]$DashboardJson = "no_stall/research/insight_law_drift_dashboard_data.json",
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

Invoke-Step "InsightDrift 1/3 Monitor drift" {
    python -m no_stall_ai.no_stall.research.insight_law_drift_monitor `
        --strength-jsonl $StrengthJsonl `
        --tracker-json $TrackerJson `
        --history-jsonl $HistoryJsonl `
        --summary-json $SummaryJson `
        --retired-jsonl $RetiredJsonl
}

Invoke-Step "InsightDrift 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_insight_law_drift_dashboard `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --retired-jsonl $RetiredJsonl `
        --output-html $DashboardHtml `
        --output-json $DashboardJson
}

Invoke-Step "InsightDrift 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --insight-law-drift-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Insight Law Drift Pipeline Finished ==="

