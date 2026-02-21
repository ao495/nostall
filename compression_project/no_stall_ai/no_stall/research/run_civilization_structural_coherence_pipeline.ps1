# ===============================================
# Civilization Structural-Coherence Pipeline (45th line)
# Steps:
#   1) compute structural coherence
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralEvolutionJson = "no_stall/research/civilization_structural_evolution.json",
    [string]$CivilizationStructuralIntelligenceJson = "no_stall/research/civilization_structural_intelligence.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$StructuralCoherenceJson = "no_stall/research/civilization_structural_coherence.json",
    [string]$StructuralCoherenceActionsJson = "no_stall/research/civilization_structural_coherence_actions.json",
    [string]$StructuralCoherenceSummaryJson = "no_stall/research/civilization_structural_coherence_summary.json",
    [string]$StructuralCoherenceDashboardHtml = "no_stall/research/civilization_structural_coherence_dashboard.html",
    [string]$StructuralCoherenceDashboardJson = "no_stall/research/civilization_structural_coherence_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "structural_coherence_$ts.log"

function Invoke-Step {
    param(
        [string]$Title,
        [scriptblock]$Body
    )
    Write-Host "=== $Title ==="
    & $Body 2>&1 | Tee-Object -FilePath $logFile -Append
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step "Structural-Coherence 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_structural_coherence_engine `
        --civilization-structural-evolution-json $CivilizationStructuralEvolutionJson `
        --civilization-structural-intelligence-json $CivilizationStructuralIntelligenceJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --output-json $StructuralCoherenceJson `
        --output-actions-json $StructuralCoherenceActionsJson `
        --output-summary-json $StructuralCoherenceSummaryJson
}

Invoke-Step "Structural-Coherence 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_structural_coherence_dashboard `
        --core-json $StructuralCoherenceJson `
        --actions-json $StructuralCoherenceActionsJson `
        --summary-json $StructuralCoherenceSummaryJson `
        --output-html $StructuralCoherenceDashboardHtml `
        --output-dashboard-json $StructuralCoherenceDashboardJson
}

Invoke-Step "Structural-Coherence 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-structural-coherence-dashboard $StructuralCoherenceDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Structural-Coherence Pipeline Finished ==="
Write-Host "structural_coherence_log=$logFile"

