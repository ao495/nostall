# ===============================================
# Law Lifecycle Pipeline (9th line)
# Steps:
#   1) maturity_calculator
#   2) auto_retire_law
#   3) build_law_lifecycle_dashboard
#   4) refresh research center
# ===============================================

param(
    [string]$LawCandidate = "no_stall/ab_test/law_candidate.json",
    [string]$LawNext = "no_stall/ab_test/law_candidate.next.json",
    [string]$LawStable = "no_stall/ab_test/law.json",
    [string]$AutoAcceptReport = "no_stall/ab_test/auto_accept_report.jsonl",
    [string]$CausalAdoptionReport = "no_stall/research/causal_adoption_report.jsonl",
    [string]$LifecycleJson = "no_stall/research/law_lifecycle_data.json",
    [string]$LifecycleReport = "no_stall/research/law_lifecycle_report.jsonl",
    [string]$RetireReport = "no_stall/research/law_retire_report.jsonl",
    [string]$LawArchiveDir = "no_stall/ab_test/law_archived",
    [string]$LifecycleHtml = "no_stall/research/law_lifecycle_dashboard.html",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json",
    [string]$ConfigPath = "no_stall/research/law_lifecycle_config.json",
    [double]$MinMaturity = 0.30,
    [double]$MaxRegression = 0.40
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

if (-not (Test-Path $LawCandidate)) {
    Write-Host "[ERROR] law candidate not found: $LawCandidate" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $LawStable)) {
    Copy-Item $LawCandidate $LawStable -Force
}

# Optional external config override.
if (Test-Path $ConfigPath) {
    try {
        $cfg = Get-Content $ConfigPath -Raw | ConvertFrom-Json
        if ($null -ne $cfg.min_maturity) { $MinMaturity = [double]$cfg.min_maturity }
        if ($null -ne $cfg.max_regression) { $MaxRegression = [double]$cfg.max_regression }
        Write-Host "[INFO] Loaded lifecycle config from $ConfigPath"
        Write-Host "[INFO] min_maturity=$MinMaturity max_regression=$MaxRegression"
    } catch {
        Write-Host "[WARN] Failed to parse lifecycle config: $ConfigPath" -ForegroundColor Yellow
    }
}

Invoke-Step "Lifecycle 1/4 Calculate maturity" {
    python -m no_stall_ai.no_stall.research.maturity_calculator `
        --rule-files $LawCandidate $LawNext $LawStable `
        --auto-accept-report $AutoAcceptReport `
        --causal-adoption-report $CausalAdoptionReport `
        --output-json $LifecycleJson `
        --emit-report $LifecycleReport
}

Invoke-Step "Lifecycle 2/4 Auto retire laws" {
    python -m no_stall_ai.no_stall.research.auto_retire_law `
        --rule-files $LawCandidate $LawNext $LawStable `
        --archive-dir $LawArchiveDir `
        --emit-report $RetireReport `
        --min-maturity $MinMaturity `
        --max-regression $MaxRegression
}

Invoke-Step "Lifecycle 3/4 Build lifecycle dashboard" {
    python -m no_stall_ai.no_stall.research.build_law_lifecycle_dashboard `
        --rule-files $LawCandidate $LawNext $LawStable `
        --lifecycle-report $LifecycleReport `
        --retire-report $RetireReport `
        --output-html $LifecycleHtml `
        --output-json $LifecycleJson
}

Invoke-Step "Lifecycle 4/4 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
        --lifecycle-dashboard $LifecycleHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== Law Lifecycle Pipeline Finished ==="

