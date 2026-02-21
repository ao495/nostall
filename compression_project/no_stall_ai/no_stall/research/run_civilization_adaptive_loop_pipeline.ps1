# ===============================================
# Civilization Adaptive-Loop Pipeline (42nd line)
# Steps:
#   1) compute adaptive-loop output
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$CivilizationMetaSupervisorOutputJson = "no_stall/research/civilization_metasupervisor_output.json",
    [string]$CivilizationMetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$CivilizationPolicyOrchestratorJson = "no_stall/research/civilization_policy_orchestrator.json",
    [string]$CivilizationAlignmentKernelJson = "no_stall/research/civilization_alignment_kernel.json",
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationCausalDecisionJson = "no_stall/research/civilization_causal_decision.json",
    [string]$CivilizationMultiAgentOutputJson = "no_stall/research/civilization_multiagent_output.json",
    [string]$CivilizationAutoExecutorOutputJson = "no_stall/research/civilization_autoexecutor_output.json",
    [string]$CivilizationAutoFeedbackOutputJson = "no_stall/research/civilization_autofeedback_output.json",
    [string]$AdaptiveLoopOutputJson = "no_stall/research/civilization_adaptive_loop_output.json",
    [string]$AdaptiveLoopHistoryJsonl = "no_stall/research/civilization_adaptive_loop_history.jsonl",
    [string]$AdaptiveLoopDashboardHtml = "no_stall/research/civilization_adaptive_loop_dashboard.html",
    [string]$AdaptiveLoopDashboardJson = "no_stall/research/civilization_adaptive_loop_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "adaptive_loop_$ts.log"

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

Invoke-Step "Adaptive-Loop 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_adaptive_loop_supervisor `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --civilization-metasupervisor-output-json $CivilizationMetaSupervisorOutputJson `
        --civilization-metapolicy-json $CivilizationMetaPolicyJson `
        --civilization-policy-orchestrator-json $CivilizationPolicyOrchestratorJson `
        --civilization-alignment-kernel-json $CivilizationAlignmentKernelJson `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-causal-decision-json $CivilizationCausalDecisionJson `
        --civilization-multiagent-output-json $CivilizationMultiAgentOutputJson `
        --civilization-autoexecutor-output-json $CivilizationAutoExecutorOutputJson `
        --civilization-autofeedback-output-json $CivilizationAutoFeedbackOutputJson `
        --output-json $AdaptiveLoopOutputJson `
        --history-jsonl $AdaptiveLoopHistoryJsonl
}

Invoke-Step "Adaptive-Loop 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_adaptive_loop_dashboard `
        --output-json $AdaptiveLoopOutputJson `
        --history-jsonl $AdaptiveLoopHistoryJsonl `
        --output-html $AdaptiveLoopDashboardHtml `
        --output-dashboard-json $AdaptiveLoopDashboardJson
}

Invoke-Step "Adaptive-Loop 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-adaptive-loop-dashboard $AdaptiveLoopDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Adaptive-Loop Pipeline Finished ==="
Write-Host "adaptive_loop_log=$logFile"

