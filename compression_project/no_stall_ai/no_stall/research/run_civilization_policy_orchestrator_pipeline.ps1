# ===============================================
# Civilization Policy-Orchestrator Pipeline (35th line)
# Steps:
#   1) compute orchestrator output
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationMetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$CivilizationMetaSupervisorOutputJson = "no_stall/research/civilization_metasupervisor_output.json",
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$CivilizationIndexHistoryJsonl = "no_stall/research/civilization_index_history.jsonl",
    [string]$CivilizationAutoDriveHistoryJsonl = "no_stall/research/civilization_autodrive_history.jsonl",
    [string]$OrchestratorJson = "no_stall/research/civilization_policy_orchestrator.json",
    [string]$OrchestratorSummaryJson = "no_stall/research/civilization_policy_orchestrator_summary.json",
    [string]$OrchestratorHistoryJsonl = "no_stall/research/civilization_policy_orchestrator_history.jsonl",
    [string]$OrchestratorDashboardHtml = "no_stall/research/civilization_policy_orchestrator_dashboard.html",
    [string]$OrchestratorDashboardJson = "no_stall/research/civilization_policy_orchestrator_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "orchestrator_$ts.log"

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

Invoke-Step "Orchestrator 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_policy_orchestrator_engine `
        --civilization-metapolicy-json $CivilizationMetaPolicyJson `
        --civilization-metasupervisor-output-json $CivilizationMetaSupervisorOutputJson `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-forecast-json $CivilizationForecastJson `
        --civilization-index-json $CivilizationIndexJson `
        --civilization-index-history-jsonl $CivilizationIndexHistoryJsonl `
        --civilization-autodrive-history-jsonl $CivilizationAutoDriveHistoryJsonl `
        --output-json $OrchestratorJson `
        --output-summary-json $OrchestratorSummaryJson `
        --history-jsonl $OrchestratorHistoryJsonl
}

Invoke-Step "Orchestrator 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_policy_orchestrator_dashboard `
        --output-json $OrchestratorJson `
        --summary-json $OrchestratorSummaryJson `
        --output-html $OrchestratorDashboardHtml `
        --output-dashboard-json $OrchestratorDashboardJson
}

Invoke-Step "Orchestrator 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-policy-orchestrator-dashboard $OrchestratorDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Policy-Orchestrator Pipeline Finished ==="
Write-Host "orchestrator_log=$logFile"

