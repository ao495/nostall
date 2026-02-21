# ===============================================
# Civilization Structural-Field Pipeline (46th line)
# Steps:
#   1) compute structural field
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralCoherenceJson = "no_stall/research/civilization_structural_coherence.json",
    [string]$CivilizationStructuralEvolutionJson = "no_stall/research/civilization_structural_evolution.json",
    [string]$CivilizationStructuralIntelligenceJson = "no_stall/research/civilization_structural_intelligence.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$StructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$StructuralFieldSummaryJson = "no_stall/research/civilization_structural_field_summary.json",
    [string]$StructuralFieldHistoryJsonl = "no_stall/research/civilization_structural_field_history.jsonl",
    [string]$StructuralFieldDashboardHtml = "no_stall/research/civilization_structural_field_dashboard.html",
    [string]$StructuralFieldDashboardJson = "no_stall/research/civilization_structural_field_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "structural_field_$ts.log"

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

Invoke-Step "Structural-Field 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_structural_field_engine `
        --civilization-structural-coherence-json $CivilizationStructuralCoherenceJson `
        --civilization-structural-evolution-json $CivilizationStructuralEvolutionJson `
        --civilization-structural-intelligence-json $CivilizationStructuralIntelligenceJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --output-json $StructuralFieldJson `
        --output-summary-json $StructuralFieldSummaryJson `
        --history-jsonl $StructuralFieldHistoryJsonl
}

Invoke-Step "Structural-Field 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_structural_field_dashboard `
        --core-json $StructuralFieldJson `
        --summary-json $StructuralFieldSummaryJson `
        --history-jsonl $StructuralFieldHistoryJsonl `
        --output-html $StructuralFieldDashboardHtml `
        --output-dashboard-json $StructuralFieldDashboardJson
}

Invoke-Step "Structural-Field 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-structural-field-dashboard $StructuralFieldDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Structural-Field Pipeline Finished ==="
Write-Host "structural_field_log=$logFile"

