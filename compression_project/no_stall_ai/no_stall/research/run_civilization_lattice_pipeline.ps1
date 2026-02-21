# ===============================================
# Civilization Lattice Pipeline (27th line)
# Steps:
#   1) build civilization lattice
#   2) build lattice dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ConceptStarmapJson = "no_stall/research/concept_starmap.json",
    [string]$ConceptStarmapSummaryJson = "no_stall/research/concept_starmap_summary.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$InsightLawStrengthJsonl = "no_stall/research/insight_law_strength.jsonl",
    [string]$InsightPrioritySummaryJson = "no_stall/research/insight_priority_summary.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$LatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$LatticeGraphCsv = "no_stall/research/civilization_lattice_graph.csv",
    [string]$LatticeDashboardHtml = "no_stall/research/civilization_lattice_dashboard.html",
    [string]$LatticeSummaryJson = "no_stall/research/civilization_lattice_summary.json",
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

Invoke-Step "Lattice 1/3 Build lattice" {
    python -m no_stall_ai.no_stall.research.civilization_lattice_builder `
        --concept-starmap-json $ConceptStarmapJson `
        --concept-starmap-summary-json $ConceptStarmapSummaryJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --insight-law-strength-jsonl $InsightLawStrengthJsonl `
        --insight-priority-summary-json $InsightPrioritySummaryJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --civilization-index-json $CivilizationIndexJson `
        --output-json $LatticeJson `
        --output-graph-csv $LatticeGraphCsv
}

Invoke-Step "Lattice 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_lattice_dashboard `
        --lattice-json $LatticeJson `
        --output-html $LatticeDashboardHtml `
        --output-summary-json $LatticeSummaryJson
}

Invoke-Step "Lattice 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-lattice-dashboard $LatticeDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Lattice Pipeline Finished ==="

