# ===============================================
# Insight Priority Pipeline (21st line)
# Steps:
#   1) compute insight priority
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ConceptStarMapJson = "no_stall/research/concept_starmap.json",
    [string]$LawDriftSummary = "no_stall/research/law_drift_summary.json",
    [string]$InsightLawStrengthJsonl = "no_stall/research/insight_law_strength.jsonl",
    [string]$InsightConceptsJsonl = "no_stall/research/insight_concepts.jsonl",
    [string]$PriorityJson = "no_stall/research/insight_priority.json",
    [string]$PriorityRankedJsonl = "no_stall/research/insight_priority_ranked.jsonl",
    [string]$DashboardHtml = "no_stall/research/insight_priority_dashboard.html",
    [string]$SummaryJson = "no_stall/research/insight_priority_summary.json",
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

Invoke-Step "InsightPriority 1/3 Route priorities" {
    python -m no_stall_ai.no_stall.research.insight_priority_router `
        --concept-starmap-json $ConceptStarMapJson `
        --law-drift-summary-json $LawDriftSummary `
        --insight-law-strength-jsonl $InsightLawStrengthJsonl `
        --insight-concepts-jsonl $InsightConceptsJsonl `
        --output-json $PriorityJson `
        --output-ranked-jsonl $PriorityRankedJsonl
}

Invoke-Step "InsightPriority 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_insight_priority_dashboard `
        --input-json $PriorityJson `
        --input-jsonl $PriorityRankedJsonl `
        --output-html $DashboardHtml `
        --output-summary-json $SummaryJson
}

Invoke-Step "InsightPriority 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --insight-priority-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Insight Priority Pipeline Finished ==="

