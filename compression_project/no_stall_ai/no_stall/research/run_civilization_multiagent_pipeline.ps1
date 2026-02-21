# ===============================================
# Civilization Multi-Agent Pipeline (39th line)
# Steps:
#   1) compute multi-agent synthesis
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationCausalDecisionJson = "no_stall/research/civilization_causal_decision.json",
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationAlignmentKernelJson = "no_stall/research/civilization_alignment_kernel.json",
    [string]$CivilizationMetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$MultiAgentOutputJson = "no_stall/research/civilization_multiagent_output.json",
    [string]$MultiAgentConsensusJson = "no_stall/research/civilization_multiagent_consensus.json",
    [string]$MultiAgentHistoryJsonl = "no_stall/research/civilization_multiagent_history.jsonl",
    [string]$MultiAgentDashboardHtml = "no_stall/research/civilization_multiagent_dashboard.html",
    [string]$MultiAgentDashboardJson = "no_stall/research/civilization_multiagent_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "multiagent_$ts.log"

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

Invoke-Step "Multi-Agent 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_multiagent_engine `
        --civilization-causal-decision-json $CivilizationCausalDecisionJson `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-alignment-kernel-json $CivilizationAlignmentKernelJson `
        --civilization-metapolicy-json $CivilizationMetaPolicyJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --output-json $MultiAgentOutputJson `
        --output-consensus-json $MultiAgentConsensusJson `
        --history-jsonl $MultiAgentHistoryJsonl
}

Invoke-Step "Multi-Agent 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_multiagent_dashboard `
        --output-json $MultiAgentOutputJson `
        --consensus-json $MultiAgentConsensusJson `
        --history-jsonl $MultiAgentHistoryJsonl `
        --output-html $MultiAgentDashboardHtml `
        --output-dashboard-json $MultiAgentDashboardJson
}

Invoke-Step "Multi-Agent 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-multiagent-dashboard $MultiAgentDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Multi-Agent Pipeline Finished ==="
Write-Host "multiagent_log=$logFile"

