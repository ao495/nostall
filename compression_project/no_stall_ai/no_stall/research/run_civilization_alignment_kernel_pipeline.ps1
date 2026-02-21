# ===============================================
# Civilization Alignment Kernel Pipeline (36th line)
# Steps:
#   1) compute kernel output and guards
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$CivilizationIndexHistoryJsonl = "no_stall/research/civilization_index_history.jsonl",
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationForecastJson = "no_stall/research/civilization_forecast.json",
    [string]$CivilizationNavigationJson = "no_stall/research/civilization_navigation.json",
    [string]$CivilizationActuatorOutputJson = "no_stall/research/civilization_actuator_output.json",
    [string]$CivilizationAutoDriveOutputJson = "no_stall/research/civilization_autodrive_output.json",
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$CivilizationMetaSupervisorOutputJson = "no_stall/research/civilization_metasupervisor_output.json",
    [string]$CivilizationMetaPolicyJson = "no_stall/research/civilization_metapolicy.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$InsightSteeringProfileJson = "no_stall/research/insight_steering_profile.json",
    [string]$InsightPriorityJson = "no_stall/research/insight_priority.json",
    [string]$KernelJson = "no_stall/research/civilization_alignment_kernel.json",
    [string]$KernelGuardsJson = "no_stall/research/civilization_alignment_kernel_guards.json",
    [string]$KernelSummaryJson = "no_stall/research/civilization_alignment_kernel_summary.json",
    [string]$KernelHistoryJsonl = "no_stall/research/civilization_alignment_kernel_history.jsonl",
    [string]$KernelDashboardHtml = "no_stall/research/civilization_alignment_kernel_dashboard.html",
    [string]$KernelDashboardJson = "no_stall/research/civilization_alignment_kernel_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "kernel_$ts.log"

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

Invoke-Step "Kernel 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_alignment_kernel_engine `
        --civilization-index-json $CivilizationIndexJson `
        --civilization-index-history-jsonl $CivilizationIndexHistoryJsonl `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-forecast-json $CivilizationForecastJson `
        --civilization-navigation-json $CivilizationNavigationJson `
        --civilization-actuator-output-json $CivilizationActuatorOutputJson `
        --civilization-autodrive-output-json $CivilizationAutoDriveOutputJson `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --civilization-metasupervisor-output-json $CivilizationMetaSupervisorOutputJson `
        --civilization-metapolicy-json $CivilizationMetaPolicyJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --insight-steering-profile-json $InsightSteeringProfileJson `
        --insight-priority-json $InsightPriorityJson `
        --output-json $KernelJson `
        --output-guards-json $KernelGuardsJson `
        --output-summary-json $KernelSummaryJson `
        --history-jsonl $KernelHistoryJsonl
}

Invoke-Step "Kernel 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_alignment_kernel_dashboard `
        --kernel-json $KernelJson `
        --guards-json $KernelGuardsJson `
        --summary-json $KernelSummaryJson `
        --output-html $KernelDashboardHtml `
        --output-dashboard-json $KernelDashboardJson
}

Invoke-Step "Kernel 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-alignment-kernel-dashboard $KernelDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Alignment Kernel Pipeline Finished ==="
Write-Host "kernel_log=$logFile"

