# ===============================================
# Hyper -> Law Next Pipeline (8th line)
# Steps:
#   1) hyper_to_law_candidates
#   2) merge_law_from_hyper
#   3) inject/merge insight_law_candidates (optional)
#   4) A/B replay (hyper+insight sources)
#   5) compare
#   6) auto-accept (causal constrained)
#   7) causal dashboard
#   8) research center refresh
# ===============================================

param(
    [string]$HyperJsonl = "no_stall/research/hyper_concepts.jsonl",
    [string]$HyperLawCandidates = "no_stall/research/hyper_law_candidates.json",
    [double]$MinHyperScore = 0.58,
    [int]$TopK = 25,

    [string]$LawNext = "no_stall/ab_test/law_candidate.next.json",
    [string]$LawActive = "no_stall/ab_test/law_candidate.json",
    [string]$MergeReport = "no_stall/research/hyper_law_merge_report.jsonl",
    [string]$InsightLawInputJsonl = "no_stall/research/insight_law_candidates.jsonl",
    [string]$InsightLawNormalizedJson = "no_stall/research/insight_law_candidates.normalized.json",

    [string]$InputLogs = "no_stall/ab_test/prod_logs.jsonl",
    [int]$Limit = 500,
    [string]$CurrentOutput = "no_stall/research/hyper_ab_output.jsonl",
    [string]$OldOutput = "no_stall/research/hyper_old_ab_output.jsonl",
    [string]$CompareOutput = "no_stall/research/hyper_compare_result.json",
    [string]$AdoptionReport = "no_stall/research/causal_adoption_report.jsonl",

    [double]$MinScore = 0.0,
    [int]$MaxRegressions = 3,
    [double]$MinCausalEffect = 0.02,

    [string]$CausalDashboardHtml = "no_stall/research/causal_adoption_dashboard.html",
    [string]$CausalDashboardJson = "no_stall/research/causal_adoption_data.json",
    [string]$HyperDashboardHtml = "no_stall/research/hyper_dashboard.html",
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

if (-not (Test-Path $HyperJsonl)) {
    Write-Host "[ERROR] hyper jsonl not found: $HyperJsonl" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $InputLogs)) {
    Write-Host "[ERROR] input logs not found: $InputLogs" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $OldOutput) -and (Test-Path $CurrentOutput)) {
    Copy-Item $CurrentOutput $OldOutput -Force
}

Invoke-Step "HyperLaw 1/7 Convert hyper to law candidates" {
    python -m no_stall_ai.no_stall.research.hyper_to_law_candidates `
        --hyper-jsonl $HyperJsonl `
        --min-hyper-score $MinHyperScore `
        --top-k $TopK `
        --output $HyperLawCandidates
}

Invoke-Step "HyperLaw 2/8 Merge hyper law candidates into law_next" {
    python -m no_stall_ai.no_stall.research.merge_law_from_hyper `
        --law-next $LawNext `
        --hyper-candidates $HyperLawCandidates `
        --output $LawNext `
        --emit-report $MergeReport `
        --event-name "hyper_law_merge"
}

Invoke-Step "HyperLaw 3/8 Merge insight law candidates (optional)" {
    if (Test-Path $InsightLawInputJsonl) {
        python -m no_stall_ai.no_stall.research.inject_insight_laws `
            --input-jsonl $InsightLawInputJsonl `
            --output-json $InsightLawNormalizedJson

        python -m no_stall_ai.no_stall.research.merge_law_from_hyper `
            --law-next $LawNext `
            --hyper-candidates $InsightLawNormalizedJson `
            --output $LawNext `
            --emit-report $MergeReport `
            --event-name "insight_law_merge"
    } else {
        Write-Host "[INFO] insight law input not found, skip merge: $InsightLawInputJsonl"
    }
}

Invoke-Step "HyperLaw 4/8 A/B replay (hyper+insight sources)" {
    python -m no_stall.ab_test.ab_replay_runner `
        --input-file $InputLogs `
        --output-file $CurrentOutput `
        --rule-file $LawNext `
        --only-new-sources hyper,insight `
        --limit $Limit
}

$oldForCompare = $OldOutput
if (-not (Test-Path $oldForCompare)) {
    $oldForCompare = $CurrentOutput
}

Invoke-Step "HyperLaw 5/8 Compare" {
    python -m no_stall_ai.no_stall.ab_test.compare_ab_runs `
        --old $oldForCompare `
        --new $CurrentOutput `
        --out $CompareOutput
}

Invoke-Step "HyperLaw 6/8 Auto-accept" {
    python -m no_stall_ai.no_stall.ab_test.auto_accept_law `
        --compare $CompareOutput `
        --next-rule $LawNext `
        --active-rule $LawActive `
        --min-score $MinScore `
        --max-regressions $MaxRegressions `
        --require-causal-improve true `
        --min-causal-effect $MinCausalEffect `
        --emit-report $AdoptionReport
}

Invoke-Step "HyperLaw 7/8 Rebuild dashboards" {
    python -m no_stall_ai.no_stall.research.build_causal_adoption_dashboard `
        --input-jsonl $AdoptionReport `
        --output-html $CausalDashboardHtml `
        --output-json $CausalDashboardJson

    python -m no_stall_ai.no_stall.research.build_hyper_dashboard `
        --hyper-jsonl $HyperJsonl `
        --hyper-summary no_stall/research/hyper_summary.json `
        --concept-units no_stall/research/concept_units.jsonl `
        --output-html $HyperDashboardHtml `
        --output-json no_stall/research/hyper_dashboard_data.json
}

Invoke-Step "HyperLaw 8/8 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --causal-adoption-dashboard $CausalDashboardHtml `
        --hyper-dashboard $HyperDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Copy-Item $CurrentOutput $OldOutput -Force
Write-Host "=== HyperLaw Pipeline Finished ==="

