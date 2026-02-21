# ===============================================
# Civilization Meta-Supervisor Pipeline (33rd line)
# Steps:
#   1) compute meta-supervisor output
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$CivilizationIndexHistoryJsonl = "no_stall/research/civilization_index_history.jsonl",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$ConceptStarmapJson = "no_stall/research/concept_starmap.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$MetaOutputJson = "no_stall/research/civilization_metasupervisor_output.json",
    [string]$MetaSummaryJson = "no_stall/research/civilization_metasupervisor_summary.json",
    [string]$MetaHistoryJsonl = "no_stall/research/civilization_metasupervisor_history.jsonl",
    [string]$MetaDashboardHtml = "no_stall/research/civilization_metasupervisor_dashboard.html",
    [string]$MetaDashboardJson = "no_stall/research/civilization_metasupervisor_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "metasupervisor_$ts.log"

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

Invoke-Step "MetaSupervisor 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_metasupervisor_engine `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --civilization-index-history-jsonl $CivilizationIndexHistoryJsonl `
        --civilization-lattice-json $CivilizationLatticeJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --concept-starmap-json $ConceptStarmapJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-forecast-json $CivilizationForecastJson `
        --history-jsonl $MetaHistoryJsonl `
        --output-json $MetaOutputJson `
        --output-summary-json $MetaSummaryJson
}

Invoke-Step "MetaSupervisor 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_metasupervisor_dashboard `
        --output-json $MetaOutputJson `
        --summary-json $MetaSummaryJson `
        --output-html $MetaDashboardHtml `
        --output-dashboard-json $MetaDashboardJson
}

Invoke-Step "MetaSupervisor 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-metasupervisor-dashboard $MetaDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Meta-Supervisor Pipeline Finished ==="
Write-Host "metasupervisor_log=$logFile"

