# ===============================================
# Civilization Causal-Decision Pipeline (38th line)
# Steps:
#   1) compute decision vector
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationAlignmentKernelJson = "no_stall/research/civilization_alignment_kernel.json",
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$CivilizationMetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$CausalDecisionJson = "no_stall/research/civilization_causal_decision.json",
    [string]$CausalActionPlanJson = "no_stall/research/civilization_causal_action_plan.json",
    [string]$CausalDecisionHistoryJsonl = "no_stall/research/civilization_causal_decision_history.jsonl",
    [string]$CausalDecisionDashboardHtml = "no_stall/research/civilization_causal_decision_dashboard.html",
    [string]$CausalDecisionDashboardJson = "no_stall/research/civilization_causal_decision_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "causal_decision_$ts.log"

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

Invoke-Step "Causal-Decision 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_causal_decision_engine `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-alignment-kernel-json $CivilizationAlignmentKernelJson `
        --civilization-index-json $CivilizationIndexJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-forecast-json $CivilizationForecastJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --civilization-metapolicy-json $CivilizationMetaPolicyJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --output-json $CausalDecisionJson `
        --output-action-plan-json $CausalActionPlanJson `
        --history-jsonl $CausalDecisionHistoryJsonl
}

Invoke-Step "Causal-Decision 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_causal_decision_dashboard `
        --decision-json $CausalDecisionJson `
        --action-plan-json $CausalActionPlanJson `
        --history-jsonl $CausalDecisionHistoryJsonl `
        --output-html $CausalDecisionDashboardHtml `
        --output-dashboard-json $CausalDecisionDashboardJson
}

Invoke-Step "Causal-Decision 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-causal-decision-dashboard $CausalDecisionDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Causal-Decision Pipeline Finished ==="
Write-Host "causal_decision_log=$logFile"

