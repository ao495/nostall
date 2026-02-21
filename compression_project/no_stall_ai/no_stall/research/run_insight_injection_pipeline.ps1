# ===============================================
# Insight Injection Pipeline (22nd line)
# Steps:
#   1) run auto-genesis injection
#   2) build injection dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$PriorityRankedJsonl = "no_stall/research/insight_priority_ranked.jsonl",
    [string]$ConceptStarMapJson = "no_stall/research/concept_starmap.json",
    [string]$InsightConceptsJsonl = "no_stall/research/insight_concepts.jsonl",
    [string]$InsightsJson = "no_stall/research/insights.json",
    [string]$GeneratedInsightsJsonl = "no_stall/research/generated_insights.jsonl",
    [string]$GeneratedInsightsSummary = "no_stall/research/generated_insights_summary.json",
    [string]$InsightsGeneratedJson = "no_stall/research/insights_generated.json",
    [string]$DashboardHtml = "no_stall/research/insight_injection_dashboard.html",
    [string]$DashboardSummaryJson = "no_stall/research/insight_injection_summary.json",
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

Invoke-Step "InsightInjection 1/3 Run auto-genesis" {
    python -m no_stall_ai.no_stall.research.insight_injection_engine `
        --priority-ranked-jsonl $PriorityRankedJsonl `
        --concept-starmap-json $ConceptStarMapJson `
        --insight-concepts-jsonl $InsightConceptsJsonl `
        --insights-json $InsightsJson `
        --out-generated-jsonl $GeneratedInsightsJsonl `
        --out-summary-json $GeneratedInsightsSummary `
        --out-insights-generated-json $InsightsGeneratedJson
}

Invoke-Step "InsightInjection 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_insight_injection_dashboard `
        --summary-json $GeneratedInsightsSummary `
        --generated-jsonl $GeneratedInsightsJsonl `
        --output-html $DashboardHtml `
        --output-summary-json $DashboardSummaryJson
}

Invoke-Step "InsightInjection 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --insight-injection-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Insight Injection Pipeline Finished ==="

