# ===============================================
# Civilization Auto-Feedback Pipeline (41st line)
# Steps:
#   1) compute auto-feedback output
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationCausalDecisionJson = "no_stall/research/civilization_causal_decision.json",
    [string]$CivilizationMultiAgentOutputJson = "no_stall/research/civilization_multiagent_output.json",
    [string]$CivilizationAutoExecutorOutputJson = "no_stall/research/civilization_autoexecutor_output.json",
    [string]$AutoFeedbackOutputJson = "no_stall/research/civilization_autofeedback_output.json",
    [string]$AutoFeedbackHistoryJsonl = "no_stall/research/civilization_autofeedback_history.jsonl",
    [string]$AutoFeedbackDashboardHtml = "no_stall/research/civilization_autofeedback_dashboard.html",
    [string]$AutoFeedbackDashboardJson = "no_stall/research/civilization_autofeedback_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "autofeedback_$ts.log"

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

Invoke-Step "Auto-Feedback 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_autofeedback_engine `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-causal-decision-json $CivilizationCausalDecisionJson `
        --civilization-multiagent-output-json $CivilizationMultiAgentOutputJson `
        --civilization-autoexecutor-output-json $CivilizationAutoExecutorOutputJson `
        --output-json $AutoFeedbackOutputJson `
        --history-jsonl $AutoFeedbackHistoryJsonl
}

Invoke-Step "Auto-Feedback 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_autofeedback_dashboard `
        --output-json $AutoFeedbackOutputJson `
        --history-jsonl $AutoFeedbackHistoryJsonl `
        --output-html $AutoFeedbackDashboardHtml `
        --output-dashboard-json $AutoFeedbackDashboardJson
}

Invoke-Step "Auto-Feedback 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-autofeedback-dashboard $AutoFeedbackDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Auto-Feedback Pipeline Finished ==="
Write-Host "autofeedback_log=$logFile"

