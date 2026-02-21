# ===============================================
# Civilization Judge Pipeline (32nd line)
# Steps:
#   1) compute judge output
#   2) build judge dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$LawDriftSummaryJson = "no_stall/research/law_drift_summary.json",
    [string]$ConceptStarmapJson = "no_stall/research/concept_starmap.json",
    [string]$JudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$JudgeSummaryJson = "no_stall/research/civilization_judge_summary.json",
    [string]$JudgeHistoryJsonl = "no_stall/research/civilization_judge_history.jsonl",
    [string]$JudgeDashboardHtml = "no_stall/research/civilization_judge_dashboard.html",
    [string]$JudgeDashboardJson = "no_stall/research/civilization_judge_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "judge_$ts.log"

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

Invoke-Step "Judge 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_judge_engine `
        --civilization-index-json $CivilizationIndexJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-forecast-json $CivilizationForecastJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --law-drift-summary-json $LawDriftSummaryJson `
        --concept-starmap-json $ConceptStarmapJson `
        --history-jsonl $JudgeHistoryJsonl `
        --output-json $JudgeOutputJson `
        --output-summary-json $JudgeSummaryJson
}

Invoke-Step "Judge 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_judge_dashboard `
        --output-json $JudgeOutputJson `
        --summary-json $JudgeSummaryJson `
        --output-html $JudgeDashboardHtml `
        --output-dashboard-json $JudgeDashboardJson
}

Invoke-Step "Judge 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-judge-dashboard $JudgeDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Judge Pipeline Finished ==="
Write-Host "judge_log=$logFile"

