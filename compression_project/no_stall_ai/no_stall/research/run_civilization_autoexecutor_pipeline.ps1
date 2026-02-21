# ===============================================
# Civilization Auto-Executor Pipeline (40th line)
# Steps:
#   1) compute auto-executor output
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationCausalDecisionJson = "no_stall/research/civilization_causal_decision.json",
    [string]$CivilizationMultiAgentConsensusJson = "no_stall/research/civilization_multiagent_consensus.json",
    [string]$CivilizationMultiAgentOutputJson = "no_stall/research/civilization_multiagent_output.json",
    [string]$CivilizationAlignmentKernelJson = "no_stall/research/civilization_alignment_kernel.json",
    [string]$CivilizationMetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$AutoExecutorOutputJson = "no_stall/research/civilization_autoexecutor_output.json",
    [string]$AutoExecutorHistoryJsonl = "no_stall/research/civilization_autoexecutor_history.jsonl",
    [string]$AutoExecutorDashboardHtml = "no_stall/research/civilization_autoexecutor_dashboard.html",
    [string]$AutoExecutorDashboardJson = "no_stall/research/civilization_autoexecutor_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "autoexecutor_$ts.log"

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

Invoke-Step "Auto-Executor 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_autoexecutor_engine `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-causal-decision-json $CivilizationCausalDecisionJson `
        --civilization-multiagent-consensus-json $CivilizationMultiAgentConsensusJson `
        --civilization-multiagent-output-json $CivilizationMultiAgentOutputJson `
        --civilization-alignment-kernel-json $CivilizationAlignmentKernelJson `
        --civilization-metapolicy-json $CivilizationMetaPolicyJson `
        --output-json $AutoExecutorOutputJson `
        --history-jsonl $AutoExecutorHistoryJsonl
}

Invoke-Step "Auto-Executor 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_autoexecutor_dashboard `
        --output-json $AutoExecutorOutputJson `
        --history-jsonl $AutoExecutorHistoryJsonl `
        --output-html $AutoExecutorDashboardHtml `
        --output-dashboard-json $AutoExecutorDashboardJson
}

Invoke-Step "Auto-Executor 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-autoexecutor-dashboard $AutoExecutorDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Auto-Executor Pipeline Finished ==="
Write-Host "autoexecutor_log=$logFile"

