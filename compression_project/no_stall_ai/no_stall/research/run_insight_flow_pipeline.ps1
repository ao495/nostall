# ===============================================
# Insight Flow Pipeline (23rd line)
# Steps:
#   1) compute flow profile
#   2) build flow dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ConceptStarMapJson = "no_stall/research/concept_starmap.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$InsightPriorityJson = "no_stall/research/insight_priority.json",
    [string]$InsightPriorityRankedJsonl = "no_stall/research/insight_priority_ranked.jsonl",
    [string]$GeneratedInsightsSummaryJson = "no_stall/research/generated_insights_summary.json",
    [string]$FlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$FlowDashboardHtml = "no_stall/research/insight_flow_dashboard.html",
    [string]$FlowSummaryJson = "no_stall/research/insight_flow_summary.json",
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

Invoke-Step "InsightFlow 1/3 Compute flow profile" {
    python -m no_stall_ai.no_stall.research.insight_flow_feedback `
        --concept-starmap-json $ConceptStarMapJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --insight-priority-json $InsightPriorityJson `
        --insight-priority-ranked-jsonl $InsightPriorityRankedJsonl `
        --generated-insights-summary-json $GeneratedInsightsSummaryJson `
        --output-json $FlowProfileJson
}

Invoke-Step "InsightFlow 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_insight_flow_dashboard `
        --profile-json $FlowProfileJson `
        --output-html $FlowDashboardHtml `
        --output-summary-json $FlowSummaryJson
}

Invoke-Step "InsightFlow 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --insight-flow-dashboard $FlowDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Insight Flow Pipeline Finished ==="

