# ===============================================
# Rule Candidate Pipeline
# Steps:
#   1) build_rule_candidate_report (build_rule_candidate_report.py)
#   2) refresh research center (build_research_center.py)
# ===============================================

param(
    [int]$Days = 3,
    [string]$Date = "",
    [int]$MinSample = 2,
    [string]$OutputJson = "no_stall/research/rule_candidate_v1.json",
    [string]$OutputHtml = "no_stall/research/rule_candidate_v1.html",
    [string]$OutputDataJson = "no_stall/research/rule_candidate_v1_data.json",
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

Invoke-Step "RuleCandidate 1/2 Build report" {
    $dateArg = @()
    if (-not [string]::IsNullOrWhiteSpace($Date)) {
        $dateArg = @("--date", $Date)
    }
    python -m no_stall_ai.no_stall.research.build_rule_candidate_report `
        --days $Days `
        --min-sample $MinSample `
        @dateArg `
        --output-json $OutputJson `
        --output-html $OutputHtml `
        --output-data-json $OutputDataJson
}

Invoke-Step "RuleCandidate 2/2 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --rule-candidate-dashboard $OutputHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Rule Candidate Pipeline Finished ==="


