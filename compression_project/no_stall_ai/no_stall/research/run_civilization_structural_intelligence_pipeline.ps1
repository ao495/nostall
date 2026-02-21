# ===============================================
# Civilization Structural-Intelligence Pipeline (43rd line)
# Steps:
#   1) compute structural intelligence
#   2) build dashboard
#   3) refresh research center
# ===============================================

param(
    [string]$CivilizationLatticeJson = "no_stall/research/civilization_lattice.json",
    [string]$CivilizationAlignmentKernelJson = "no_stall/research/civilization_alignment_kernel.json",
    [string]$CivilizationMetaCausalityJson = "no_stall/research/civilization_meta_causality.json",
    [string]$CivilizationMetaSupervisorOutputJson = "no_stall/research/civilization_metasupervisor_output.json",
    [string]$ConceptStarMapJson = "no_stall/research/concept_starmap.json",
    [string]$InsightFlowProfileJson = "no_stall/research/insight_flow_profile.json",
    [string]$CivilizationIndexJson = "no_stall/research/civilization_index.json",
    [string]$CivilizationAdaptiveLoopOutputJson = "no_stall/research/civilization_adaptive_loop_output.json",
    [string]$CivilizationCausalDecisionJson = "no_stall/research/civilization_causal_decision.json",
    [string]$CivilizationPolicyOrchestratorJson = "no_stall/research/civilization_policy_orchestrator.json",
    [string]$CivilizationAutoExecutorOutputJson = "no_stall/research/civilization_autoexecutor_output.json",
    [string]$CivilizationJudgeOutputJson = "no_stall/research/civilization_judge_output.json",
    [string]$StructuralIntelligenceJson = "no_stall/research/civilization_structural_intelligence.json",
    [string]$StructuralIntelligenceActionsJson = "no_stall/research/civilization_structural_intelligence_actions.json",
    [string]$StructuralIntelligenceSummaryJson = "no_stall/research/civilization_structural_intelligence_summary.json",
    [string]$StructuralIntelligenceHistoryJsonl = "no_stall/research/civilization_structural_intelligence_history.jsonl",
    [string]$StructuralIntelligenceDashboardHtml = "no_stall/research/civilization_structural_intelligence_dashboard.html",
    [string]$StructuralIntelligenceDashboardJson = "no_stall/research/civilization_structural_intelligence_dashboard.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$logDir = "no_stall/research/logs"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$logFile = Join-Path $logDir "structural_intelligence_$ts.log"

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

Invoke-Step "Structural-Intelligence 1/3 Compute output" {
    python -m no_stall_ai.no_stall.research.civilization_structural_intelligence_engine `
        --civilization-lattice-json $CivilizationLatticeJson `
        --civilization-alignment-kernel-json $CivilizationAlignmentKernelJson `
        --civilization-meta-causality-json $CivilizationMetaCausalityJson `
        --civilization-metasupervisor-output-json $CivilizationMetaSupervisorOutputJson `
        --concept-starmap-json $ConceptStarMapJson `
        --insight-flow-profile-json $InsightFlowProfileJson `
        --civilization-index-json $CivilizationIndexJson `
        --civilization-adaptive-loop-output-json $CivilizationAdaptiveLoopOutputJson `
        --civilization-causal-decision-json $CivilizationCausalDecisionJson `
        --civilization-policy-orchestrator-json $CivilizationPolicyOrchestratorJson `
        --civilization-autoexecutor-output-json $CivilizationAutoExecutorOutputJson `
        --civilization-judge-output-json $CivilizationJudgeOutputJson `
        --output-json $StructuralIntelligenceJson `
        --output-actions-json $StructuralIntelligenceActionsJson `
        --output-summary-json $StructuralIntelligenceSummaryJson `
        --history-jsonl $StructuralIntelligenceHistoryJsonl
}

Invoke-Step "Structural-Intelligence 2/3 Build dashboard" {
    python -m no_stall_ai.no_stall.research.build_civilization_structural_intelligence_dashboard `
        --core-json $StructuralIntelligenceJson `
        --actions-json $StructuralIntelligenceActionsJson `
        --summary-json $StructuralIntelligenceSummaryJson `
        --history-jsonl $StructuralIntelligenceHistoryJsonl `
        --output-html $StructuralIntelligenceDashboardHtml `
        --output-dashboard-json $StructuralIntelligenceDashboardJson
}

Invoke-Step "Structural-Intelligence 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --civilization-structural-intelligence-dashboard $StructuralIntelligenceDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Civilization Structural-Intelligence Pipeline Finished ==="
Write-Host "structural_intelligence_log=$logFile"

