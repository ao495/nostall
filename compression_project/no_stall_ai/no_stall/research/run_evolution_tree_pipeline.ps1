# ===============================================
# Evolution Tree Pipeline (10th line)
# Steps:
#   1) Build evolution tree summary/jsonl
#   2) Build evolution tree dashboard
#   3) Refresh research center
# ===============================================

param(
    [string]$ConceptUnits = "no_stall/research/concept_units.jsonl",
    [string]$HyperLawCandidates = "no_stall/research/hyper_law_candidates.json",
    [string]$LifecycleReport = "no_stall/research/law_lifecycle_report.jsonl",
    [string]$RetireReport = "no_stall/research/law_retire_report.jsonl",
    [string]$EvolutionSummary = "no_stall/research/evolution_tree_summary.json",
    [string]$EvolutionJsonl = "no_stall/research/evolution_tree.jsonl",
    [string]$EvolutionDashboardHtml = "no_stall/research/evolution_tree_dashboard.html",
    [string]$EvolutionDashboardJson = "no_stall/research/evolution_tree_data.json",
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

Invoke-Step "Evolution 1/3 Build tree" {
    python -m no_stall_ai.no_stall.research.evolution_tree_builder `
        --concept-units $ConceptUnits `
        --hyper-law-candidates $HyperLawCandidates `
        --lifecycle-report $LifecycleReport `
        --retire-report $RetireReport `
        --output-json $EvolutionSummary `
        --output-jsonl $EvolutionJsonl
}

Invoke-Step "Evolution 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_evolution_tree_dashboard `
        --input-json $EvolutionSummary `
        --output-html $EvolutionDashboardHtml `
        --output-json $EvolutionDashboardJson
}

Invoke-Step "Evolution 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --evolution-tree-dashboard $EvolutionDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Evolution Tree Pipeline Finished ==="

