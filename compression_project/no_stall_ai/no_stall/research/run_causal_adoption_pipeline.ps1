# ===============================================
# Causal Adoption Pipeline (Design Evolution Line)
# Steps:
#   1. Extract causal candidates from concept pool
#   2. Merge candidates into law_candidate.next.json
#   3. Replay A/B with updated next rule
#   4. Compare old/new outputs
#   5. Auto-accept using causal-aware criteria
#   6. Build causal adoption dashboard
#   7. Refresh research center (7 tabs)
# ===============================================

param(
    [string]$ConceptPool = "no_stall/concept_digger/concept_pool.jsonl",
    [string]$CandidatesJson = "no_stall/research/causal_rule_candidates.json",
    [string]$CausalReportJsonl = "no_stall/research/causal_adoption_report.jsonl",
    [double]$ConfidenceMin = 0.75,
    [double]$EvidenceMin = 0.60,
    [double]$ImpactMin = 0.70,
    [int]$MaxRules = 10,

    [string]$InputLogs = "no_stall/ab_test/prod_logs.jsonl",
    [int]$Limit = 500,
    [string]$ActiveRule = "no_stall/ab_test/law_candidate.json",
    [string]$NextRule = "no_stall/ab_test/law_candidate.next.json",
    [string]$CurrentOutput = "no_stall/ab_test/ab_output.jsonl",
    [string]$OldOutput = "no_stall/ab_test/old_ab_output.jsonl",
    [string]$CompareOutput = "no_stall/ab_test/compare_result.json",

    [double]$MinScore = 0.0,
    [int]$MaxRegressions = 3,
    [double]$MinCausalEffect = 0.0,

    [string]$CausalDashboardHtml = "no_stall/research/causal_adoption_dashboard.html",
    [string]$CausalDashboardJson = "no_stall/research/causal_adoption_data.json",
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

if (-not (Test-Path $ConceptPool)) {
    Write-Host "[ERROR] concept pool not found: $ConceptPool" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $InputLogs)) {
    Write-Host "[ERROR] input logs not found: $InputLogs" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $OldOutput) -and (Test-Path $CurrentOutput)) {
    Copy-Item $CurrentOutput $OldOutput -Force
    Write-Host "[INFO] Seeded old output from current output: $OldOutput"
}

Invoke-Step "Causal 1/7 Extract causal candidates" {
    python -m no_stall_ai.no_stall.research.extract_causal_rules `
        --concept-pool $ConceptPool `
        --confidence-min $ConfidenceMin `
        --evidence-min $EvidenceMin `
        --impact-min $ImpactMin `
        --output $CandidatesJson
}

Invoke-Step "Causal 2/7 Merge into next law (non-destructive)" {
    python -m no_stall_ai.no_stall.research.update_law_candidate_with_causal `
        --law-next $NextRule `
        --candidates $CandidatesJson `
        --output $NextRule `
        --max-rules $MaxRules `
        --emit-report $CausalReportJsonl
}

Invoke-Step "Causal 3/7 Replay A/B" {
    python -m no_stall.ab_test.ab_replay_runner `
        --input-file $InputLogs `
        --output-file $CurrentOutput `
        --rule-file $NextRule `
        --limit $Limit
}

$oldForCompare = $OldOutput
if (-not (Test-Path $oldForCompare)) {
    $oldForCompare = $CurrentOutput
    Write-Host "[INFO] old output not found. Fallback to self-compare: $CurrentOutput"
}

Invoke-Step "Causal 4/7 Compare old/new" {
    python -m no_stall_ai.no_stall.ab_test.compare_ab_runs `
        --old $oldForCompare `
        --new $CurrentOutput `
        --out $CompareOutput
}

Invoke-Step "Causal 5/7 Auto-accept with causal gate" {
    python -m no_stall_ai.no_stall.ab_test.auto_accept_law `
        --compare $CompareOutput `
        --next-rule $NextRule `
        --active-rule $ActiveRule `
        --min-score $MinScore `
        --max-regressions $MaxRegressions `
        --require-causal-improve true `
        --min-causal-effect $MinCausalEffect `
        --emit-report $CausalReportJsonl
}

Invoke-Step "Causal 6/7 Build causal adoption dashboard" {
    python -m no_stall_ai.no_stall.research.build_causal_adoption_dashboard `
        --input-jsonl $CausalReportJsonl `
        --output-html $CausalDashboardHtml `
        --output-json $CausalDashboardJson
}

Invoke-Step "Causal 7/7 Refresh research center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --causal-adoption-dashboard $CausalDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Copy-Item $CurrentOutput $OldOutput -Force
Write-Host "[INFO] Updated old baseline: $OldOutput"
Write-Host "=== Causal Adoption Pipeline Finished ==="

