# ===============================================
# Civilization Meta-Causality Pipeline (37th line)
# Steps:
#   1) compute causal graph
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationIndexHistoryJsonl = "no_stall/research/civilization_index_history.jsonl",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$CivilizationMetaSupervisorOutputJson = "no_stall/research/civilization_metasupervisor_output.json",
    [string]$CivilizationMetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightPriorityJson = "no_stall/research/insight_priority.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$CivilizationAutoDriveHistoryJsonl = "no_stall/research/civilization_autodrive_history.jsonl",
    [string]$CivilizationActuatorHistoryJsonl = "no_stall/research/civilization_actuator_history.jsonl",
    [string]$CivilizationJudgeHistoryJsonl = "no_stall/research/civilization_judge_history.jsonl",
    [string]$MetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$MetaCausalitySummaryJson = "no_stall/research/civilization_meta_causality_summary.json",
    [string]$MetaCausalityGraphCsv = "no_stall/research/civilization_meta_causality_graph.csv",
    [string]$MetaCausalityHistoryJsonl = "no_stall/research/civilization_meta_causality_history.jsonl",
    [string]$MetaCausalityDashboardHtml = "no_stall/research/civilization_meta_causality_dashboard.html",
    [string]$MetaCausalityDashboardJson = "no_stall/research/civilization_meta_causality_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "meta_causality_$ts.log"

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

Invoke-Step "Meta-Causality 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_meta_causality_engine `
        --civilization-index-history-jsonl $CivilizationIndexHistoryJsonl `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-forecast-json $CivilizationForecastJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --civilization-metasupervisor-output-json $CivilizationMetaSupervisorOutputJson `
        --civilization-metapolicy-json $CivilizationMetaPolicyJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-priority-json $InsightPriorityJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --civilization-autodrive-history-jsonl $CivilizationAutoDriveHistoryJsonl `
        --civilization-actuator-history-jsonl $CivilizationActuatorHistoryJsonl `
        --civilization-judge-history-jsonl $CivilizationJudgeHistoryJsonl `
        --output-json $MetaCausalityJson `
        --output-summary-json $MetaCausalitySummaryJson `
        --output-graph-csv $MetaCausalityGraphCsv `
        --history-jsonl $MetaCausalityHistoryJsonl
}

Invoke-Step "Meta-Causality 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_meta_causality_dashboard `
        --output-json $MetaCausalityJson `
        --summary-json $MetaCausalitySummaryJson `
        --output-html $MetaCausalityDashboardHtml `
        --output-dashboard-json $MetaCausalityDashboardJson
}

Invoke-Step "Meta-Causality 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-meta-causality-dashboard $MetaCausalityDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Meta-Causality Pipeline Finished ==="
Write-Host "meta_causality_log=$logFile"

