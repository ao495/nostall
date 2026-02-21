# ===============================================
# Rule Evolution Pipeline (D3)
# Steps:
#   1) evolve rule weights (build_rule_candidate_report.py with D3 inputs)
#   2) build evolution monitor + merge candidates (build_rule_evolution_monitor.py)
#   3) refresh research center (build_research_center.py)
# ===============================================

param(
    [int]$Days = 3,
    [string]$Date = "",
    [int]$MinSample = 2,
    [string]$ReasonerDailyReport = "no_stall/research/reasoner_daily_report.json",
    [string]$OutputJson = "no_stall/research/rule_candidate_v1.json",
    [string]$OutputHtml = "no_stall/research/rule_candidate_v1.html",
    [string]$OutputDataJson = "no_stall/research/rule_candidate_v1_data.json",
    [string]$EvolutionHistoryJsonl = "no_stall/research/rule_weight_history.jsonl",
    [string]$EvolutionOutputJson = "no_stall/research/rule_evolution_monitor.json",
    [string]$EvolutionOutputHtml = "no_stall/research/rule_evolution_monitor.html",
    [string]$EvolutionOutputDataJson = "no_stall/research/rule_evolution_monitor_data.json",
    [string]$MergeCandidatesJson = "no_stall/research/rule_merge_candidates_v1.json",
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

Invoke-Step "RuleEvolution 1/2 Evolve weights" {
    $dateArg = @()
    if (-not [string]::IsNullOrWhiteSpace($Date)) {
        $dateArg = @("--date", $Date)
    }
    python -m no_stall_ai.no_stall.research.build_rule_candidate_report `
        --days $Days `
        --min-sample $MinSample `
        @dateArg `
        --reasoner-daily-report $ReasonerDailyReport `
        --output-json $OutputJson `
        --output-html $OutputHtml `
        --output-data-json $OutputDataJson
}

Invoke-Step "RuleEvolution 2/3 Build evolution monitor" {
    python -m no_stall_ai.no_stall.research.build_rule_evolution_monitor `
        --rule-candidate-json $OutputJson `
        --reasoner-daily-report $ReasonerDailyReport `
        --history-jsonl $EvolutionHistoryJsonl `
        --output-json $EvolutionOutputJson `
        --output-html $EvolutionOutputHtml `
        --output-data-json $EvolutionOutputDataJson `
        --merge-candidates-json $MergeCandidatesJson
}

Invoke-Step "RuleEvolution 3/3 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --rule-candidate-dashboard $OutputHtml `
        --rule-evolution-dashboard $EvolutionOutputHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Rule Evolution Pipeline Finished ==="

