# ===============================================
# Concept StarMap Pipeline (20th line)
# Steps:
#   1) build starmap graph
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ConceptJsonl = "no_stall/research/insight_concepts.jsonl",
    [string]$LawDriftSummary = "no_stall/research/law_drift_summary.json",
    [string]$StrengthJsonl = "no_stall/research/insight_law_strength.jsonl",
    [string]$StarMapJson = "no_stall/research/concept_starmap.json",
    [string]$GraphCsv = "no_stall/research/concept_starmap_graph.csv",
    [string]$DashboardHtml = "no_stall/research/concept_starmap_dashboard.html",
    [string]$SummaryJson = "no_stall/research/concept_starmap_summary.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json",
    [double]$EdgeThreshold = 0.45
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

Invoke-Step "StarMap 1/3 Build graph" {
    python -m no_stall_ai.no_stall.research.concept_starmap_builder `
        --concept-jsonl $ConceptJsonl `
        --law-drift-summary $LawDriftSummary `
        --strength-jsonl $StrengthJsonl `
        --output-json $StarMapJson `
        --output-graph-csv $GraphCsv `
        --edge-threshold $EdgeThreshold
}

Invoke-Step "StarMap 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_concept_starmap_dashboard `
        --input-json $StarMapJson `
        --output-html $DashboardHtml `
        --output-summary-json $SummaryJson
}

Invoke-Step "StarMap 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --concept-starmap-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Concept StarMap Pipeline Finished ==="

