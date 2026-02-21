# ===============================================
# Civilization Behavioral-Dynamics Pipeline (47th line)
# Steps:
#   1) compute behavioral dynamics
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationStructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$CivilizationStructuralCoherenceJson = "no_stall/research/civilization_structural_coherence.json",
    [string]$CivilizationStructuralEvolutionJson = "no_stall/research/civilization_structural_evolution.json",
    [string]$CivilizationStructuralIntelligenceJson = "no_stall/research/civilization_structural_intelligence.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$BehavioralDynamicsJson = "no_stall/research/civilization_behavioral_dynamics.json",
    [string]$BehavioralDynamicsActionsJson = "no_stall/research/civilization_behavioral_dynamics_actions.json",
    [string]$BehavioralDynamicsSummaryJson = "no_stall/research/civilization_behavioral_dynamics_summary.json",
    [string]$BehavioralDynamicsHistoryJsonl = "no_stall/research/civilization_behavioral_dynamics_history.jsonl",
    [string]$BehavioralDynamicsDashboardHtml = "no_stall/research/civilization_behavioral_dynamics_dashboard.html",
    [string]$BehavioralDynamicsDashboardJson = "no_stall/research/civilization_behavioral_dynamics_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "behavioral_dynamics_$ts.log"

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

Invoke-Step "Behavioral-Dynamics 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_behavioral_dynamics_engine `
        --civilization-structural-field-json $CivilizationStructuralFieldJson `
        --civilization-structural-coherence-json $CivilizationStructuralCoherenceJson `
        --civilization-structural-evolution-json $CivilizationStructuralEvolutionJson `
        --civilization-structural-intelligence-json $CivilizationStructuralIntelligenceJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --output-json $BehavioralDynamicsJson `
        --output-actions-json $BehavioralDynamicsActionsJson `
        --output-summary-json $BehavioralDynamicsSummaryJson `
        --history-jsonl $BehavioralDynamicsHistoryJsonl
}

Invoke-Step "Behavioral-Dynamics 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_behavioral_dynamics_dashboard `
        --core-json $BehavioralDynamicsJson `
        --actions-json $BehavioralDynamicsActionsJson `
        --summary-json $BehavioralDynamicsSummaryJson `
        --history-jsonl $BehavioralDynamicsHistoryJsonl `
        --output-html $BehavioralDynamicsDashboardHtml `
        --output-dashboard-json $BehavioralDynamicsDashboardJson
}

Invoke-Step "Behavioral-Dynamics 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-behavioral-dynamics-dashboard $BehavioralDynamicsDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Behavioral-Dynamics Pipeline Finished ==="
Write-Host "behavioral_dynamics_log=$logFile"

