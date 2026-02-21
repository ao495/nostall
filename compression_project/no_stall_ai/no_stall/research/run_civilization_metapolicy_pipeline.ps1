# ===============================================
# Civilization Meta-Policy Pipeline (34th line)
# Steps:
#   1) compute meta-policy
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationMetaSupervisorOutputJson = "no_stall/research/civilization_metasupervisor_output.json",
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$MetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$MetaPolicySummaryJson = "no_stall/research/civilization_metapolicy_summary.json",
    [string]$MetaPolicyHistoryJsonl = "no_stall/research/civilization_metapolicy_history.jsonl",
    [string]$MetaPolicyDashboardHtml = "no_stall/research/civilization_metapolicy_dashboard.html",
    [string]$MetaPolicyDashboardJson = "no_stall/research/civilization_metapolicy_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "metapolicy_$ts.log"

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

Invoke-Step "MetaPolicy 1/3 Compute policy" {
    python -m no_stall_ai.no_stall.research.civilization_metapolicy_engine `
        --civilization-metasupervisor-output-json $CivilizationMetaSupervisorOutputJson `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --output-json $MetaPolicyJson `
        --output-summary-json $MetaPolicySummaryJson `
        --history-jsonl $MetaPolicyHistoryJsonl
}

Invoke-Step "MetaPolicy 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_metapolicy_dashboard `
        --policy-json $MetaPolicyJson `
        --summary-json $MetaPolicySummaryJson `
        --output-html $MetaPolicyDashboardHtml `
        --output-dashboard-json $MetaPolicyDashboardJson
}

Invoke-Step "MetaPolicy 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-metapolicy-dashboard $MetaPolicyDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Meta-Policy Pipeline Finished ==="
Write-Host "metapolicy_log=$logFile"

