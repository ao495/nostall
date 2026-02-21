# ===============================================
# Concept-Digger Pipeline (A: Structure/Causal/Phenomenon)
# Steps:
#   1. Run parallel controller
#   2. Build Concept-Digger dashboard
#   3. Build Research Center
# ===============================================

param(
    [string]$ApiJsonl = "no_stall/ab_test/ab_output.jsonl",
    [string]$MathJsonl = "no_stall/mini_math/mini_math_results.jsonl",
    [string]$BehaviorJsonl = "no_stall/mini_behavior/mini_behavior_log.jsonl",
    [string]$ConceptDraftJsonl = "no_stall/concept_digger/concept_draft.jsonl",
    [string]$ConceptPoolJsonl = "no_stall/concept_digger/concept_pool.jsonl",
    [string]$XpJsonl = "no_stall/concept_digger/xp_feedback.jsonl",
    [int]$PerSourceLimit = 80,
    [string]$DashboardHtml = "no_stall/concept_digger/dashboard/concept_digger_dashboard.html",
    [string]$DashboardJson = "no_stall/concept_digger/dashboard/concept_digger_data.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Invoke-Step {
    param(
        [string]$Title,
        [scriptblock]$Body
    )
    Write-Host "=== $Title ==="
    & $Body
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step "ConceptDigger 1/3 Parallel controller" {
    python -m no_stall.concept_digger.parallel_controller `
        --api-jsonl $ApiJsonl `
        --math-jsonl $MathJsonl `
        --behavior-jsonl $BehaviorJsonl `
        --concept-draft-jsonl $ConceptDraftJsonl `
        --concept-pool-jsonl $ConceptPoolJsonl `
        --xp-jsonl $XpJsonl `
        --per-source-limit $PerSourceLimit
}

Invoke-Step "ConceptDigger 2/3 Build dashboard" {
    python -m no_stall.concept_digger.build_concept_digger_dashboard `
        --pool-jsonl $ConceptPoolJsonl `
        --draft-jsonl $ConceptDraftJsonl `
        --output-html $DashboardHtml `
        --output-json $DashboardJson
}

Invoke-Step "ConceptDigger 3/3 Build research center" {
    python no_stall/dashboard/build_research_center.py `
        --concept-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Concept-Digger Pipeline Finished ==="
