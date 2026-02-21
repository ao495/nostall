# ===============================================
# Civilization Internal Adaptation Pipeline (54th line)
# Steps:
#   1) compute internal adaptation engine
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$ExternalConstraintsJson = "no_stall/research/civilization_external_constraints.json",
    [string]$StructuralFieldJson = "no_stall/research/civilization_structural_field.json",
    [string]$StructuralCoherenceJson = "no_stall/research/civilization_structural_coherence.json",
    [string]$BehavioralDynamicsJson = "no_stall/research/civilization_behavioral_dynamics.json",
    [string]$DiversityCoherenceJson = "no_stall/research/civilization_diversity_coherence.json",
    [string]$OutputJson = "no_stall/research/civilization_internal_adaptation.json",
    [string]$SummaryJson = "no_stall/research/civilization_internal_adaptation_summary.json",
    [string]$HistoryJsonl = "no_stall/research/civilization_internal_adaptation_history.jsonl",
    [string]$DashboardHtml = "no_stall/research/civilization_internal_adaptation_dashboard.html",
    [string]$DashboardJson = "no_stall/research/civilization_internal_adaptation_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "civilization_internal_adaptation_$ts.log"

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

Invoke-Step "Internal Adaptation 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_internal_adaptation_engine `
        --external-constraints-json $ExternalConstraintsJson `
        --structural-field-json $StructuralFieldJson `
        --structural-coherence-json $StructuralCoherenceJson `
        --behavioral-dynamics-json $BehavioralDynamicsJson `
        --diversity-coherence-json $DiversityCoherenceJson `
        --output-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl
}

Invoke-Step "Internal Adaptation 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_internal_adaptation_dashboard `
        --core-json $OutputJson `
        --summary-json $SummaryJson `
        --history-jsonl $HistoryJsonl `
        --output-html $DashboardHtml `
        --output-dashboard-json $DashboardJson
}

Invoke-Step "Internal Adaptation 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-internal-adaptation-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Internal Adaptation Pipeline Finished ==="
Write-Host "civilization_internal_adaptation_log=$logFile"

