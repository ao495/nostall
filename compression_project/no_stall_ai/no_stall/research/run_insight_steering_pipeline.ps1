# ===============================================
# Insight Steering Pipeline (24th line)
# Steps:
#   1) compute steering profile
#   2) build steering dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$ConceptStarMapJson = "no_stall/research/concept_starmap.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$InsightPriorityRankedJsonl = "no_stall/research/insight_priority_ranked.jsonl",
    [string]$GeneratedInsightsJsonl = "no_stall/research/generated_insights.jsonl",
    [string]$SteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$SteeringDashboardHtml = "no_stall/research/insight_steering_dashboard.html",
    [string]$SteeringSummaryJson = "no_stall/research/insight_steering_summary.json",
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

Invoke-Step "InsightSteering 1/3 Compute steering profile" {
    python -m no_stall_ai.no_stall.research.insight_steering_engine `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --concept-starmap-json $ConceptStarMapJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --insight-priority-ranked-jsonl $InsightPriorityRankedJsonl `
        --generated-insights-jsonl $GeneratedInsightsJsonl `
        --output-json $SteeringProfileJson
}

Invoke-Step "InsightSteering 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_insight_steering_dashboard `
        --profile-json $SteeringProfileJson `
        --output-html $SteeringDashboardHtml `
        --output-summary-json $SteeringSummaryJson
}

Invoke-Step "InsightSteering 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --insight-steering-dashboard $SteeringDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Insight Steering Pipeline Finished ==="

