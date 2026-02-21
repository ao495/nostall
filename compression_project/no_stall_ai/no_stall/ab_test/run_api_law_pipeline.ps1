# ===============================================
# run_api_law_pipeline.ps1
# NoStall API-Law automation pipeline
# A/B -> Law Update -> Compare -> Auto-Accept -> Report
# ===============================================

param(
    [string]$InputLogs = "no_stall/ab_test/prod_logs.jsonl",
    [int]$Limit = 500,
    [string]$BaseRule = "no_stall/ab_test/law_candidate.json",
    [string]$NextRule = "no_stall/ab_test/law_candidate.next.json",
    [string]$CurrentOutput = "no_stall/ab_test/ab_output.jsonl",
    [string]$OldOutput = "no_stall/ab_test/old_ab_output.jsonl",
    [string]$CompareOutput = "no_stall/ab_test/compare_result.json",
    [string]$ReportOutput = "no_stall/ab_test/auto_accept_report.jsonl",
    [string]$DashboardHtml = "no_stall/ab_test/dashboard/api_law_dashboard.html",
    [string]$DashboardJson = "no_stall/ab_test/dashboard/api_law_data.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json",
    [double]$MinScore = 0.0,
    [int]$MaxRegressions = 3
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

if (-not (Test-Path $InputLogs)) {
    Write-Host "[ERROR] Input log file not found: $InputLogs" -ForegroundColor Red
    exit 1
}

# Seed old output from current output for first compare run
if (-not (Test-Path $OldOutput) -and (Test-Path $CurrentOutput)) {
    Copy-Item $CurrentOutput $OldOutput -Force
    Write-Host "[INFO] Seeded old output from current output: $OldOutput"
}

Invoke-Step "1/4 A/B Replay Runner" {
    python -m no_stall.ab_test.ab_replay_runner `
        --input-file $InputLogs `
        --output-file $CurrentOutput `
        --limit $Limit
}

Invoke-Step "2/4 Update Law Candidate" {
    python no_stall/ab_test/update_law_candidate.py `
        --input-jsonl $CurrentOutput `
        --base-rule $BaseRule `
        --output $NextRule
}

# Fallback to self-compare when old output is missing
$oldForCompare = $OldOutput
if (-not (Test-Path $oldForCompare)) {
    $oldForCompare = $CurrentOutput
    Write-Host "[INFO] old output not found. Fallback to self-compare: $CurrentOutput"
}

Invoke-Step "3/4 Compare Old/New A/B Results" {
    python no_stall/ab_test/compare_ab_runs.py `
        --old $oldForCompare `
        --new $CurrentOutput `
        --out $CompareOutput
}

Invoke-Step "4/4 Auto-Accept Law" {
    python no_stall/ab_test/auto_accept_law.py `
        --compare $CompareOutput `
        --next-rule $NextRule `
        --active-rule $BaseRule `
        --min-score $MinScore `
        --max-regressions $MaxRegressions `
        --emit-report $ReportOutput
}

Invoke-Step "5/5 Build Dashboard" {
    python no_stall/ab_test/build_dashboard.py `
        --report $ReportOutput `
        --output-html $DashboardHtml `
        --output-json $DashboardJson
}

Invoke-Step "6/6 Build Research Center" {
    python no_stall/dashboard/build_research_center.py `
        --api-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

# Update baseline for the next run
Copy-Item $CurrentOutput $OldOutput -Force
Write-Host "[INFO] Updated old baseline: $OldOutput"
Write-Host "=== Pipeline Finish ==="
