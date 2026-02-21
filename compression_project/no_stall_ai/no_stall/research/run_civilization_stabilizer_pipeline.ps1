# ===============================================
# Civilization Auto-Stabilizer Pipeline (26th line)
# Steps:
#   1) compute stabilizer profile
#   2) build stabilizer dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$InsightPrioritySummaryJson = "no_stall/research/insight_priority_summary.json",
    [string]$ConceptStarmapSummaryJson = "no_stall/research/concept_starmap_summary.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$StabilizerProfileJson = "no_stall/research/civilization_stabilizer_profile.json",
    [string]$StabilizerSummaryJson = "no_stall/research/civilization_stabilizer_summary.json",
    [string]$StabilizerDashboardHtml = "no_stall/research/civilization_stabilizer_dashboard.html",
    [string]$StabilizerDashboardJson = "no_stall/research/civilization_stabilizer_dashboard.json",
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

Invoke-Step "AutoStabilizer 1/3 Compute profile" {
    python -m no_stall_ai.no_stall.research.civilization_stabilizer_engine `
        --civilization-index-json $CivilizationIndexJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --insight-priority-summary-json $InsightPrioritySummaryJson `
        --concept-starmap-summary-json $ConceptStarmapSummaryJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --output-profile-json $StabilizerProfileJson `
        --output-summary-json $StabilizerSummaryJson
}

Invoke-Step "AutoStabilizer 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_stabilizer_dashboard `
        --profile-json $StabilizerProfileJson `
        --summary-json $StabilizerSummaryJson `
        --output-html $StabilizerDashboardHtml `
        --output-dashboard-json $StabilizerDashboardJson
}

Invoke-Step "AutoStabilizer 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-stabilizer-dashboard $StabilizerDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Auto-Stabilizer Pipeline Finished ==="

