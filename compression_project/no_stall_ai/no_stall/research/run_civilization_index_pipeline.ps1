# ===============================================
# Civilization Index Pipeline (25th line)
# Steps:
#   1) compute civilization index
#   2) build civilization index dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$InsightPrioritySummaryJson = "no_stall/research/insight_priority_summary.json",
    [string]$ConceptStarmapSummaryJson = "no_stall/research/concept_starmap_summary.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$InsightLawStrengthJsonl = "no_stall/research/insight_law_strength.jsonl",
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$CivilizationIndexHistoryJsonl = "no_stall/research/civilization_index_history.jsonl",
    [string]$CivilizationIndexDashboardHtml = "no_stall/research/civilization_index_dashboard.html",
    [string]$CivilizationIndexSummaryJson = "no_stall/research/civilization_index_summary.json",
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

Invoke-Step "CivilizationIndex 1/3 Compute index" {
    python -m no_stall_ai.no_stall.research.civilization_index_engine `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --insight-priority-summary-json $InsightPrioritySummaryJson `
        --concept-starmap-summary-json $ConceptStarmapSummaryJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --insight-law-strength-jsonl $InsightLawStrengthJsonl `
        --output-json $CivilizationIndexJson `
        --history-jsonl $CivilizationIndexHistoryJsonl
}

Invoke-Step "CivilizationIndex 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_index_dashboard `
        --index-json $CivilizationIndexJson `
        --history-jsonl $CivilizationIndexHistoryJsonl `
        --output-html $CivilizationIndexDashboardHtml `
        --output-summary-json $CivilizationIndexSummaryJson
}

Invoke-Step "CivilizationIndex 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-index-dashboard $CivilizationIndexDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Index Pipeline Finished ==="

