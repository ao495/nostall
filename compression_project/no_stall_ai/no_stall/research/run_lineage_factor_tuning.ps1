# ===============================================
# Lineage Factor Tuning Pipeline
# Steps:
#   1) compare_lineage_effect
#   2) lineage_factor_tuner
# ===============================================

param(
    [string]$BeforeScores = "no_stall/research/lineage_before_scores.json",
    [string]$AfterScores = "no_stall/research/lineage_after_scores.json",
    [string]$EffectReport = "no_stall/research/lineage_effect_report.json",
    [string]$CurrentConfig = "no_stall/config/driver_lineage_config.json",
    [string]$OutConfig = "no_stall/config/driver_lineage_config.json",
    [string]$OutSummary = "no_stall/research/lineage_factor_next.json",
    [double]$K = 0.1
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

if (-not (Test-Path $BeforeScores)) {
    Write-Host "[ERROR] before scores not found: $BeforeScores" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $AfterScores)) {
    Write-Host "[ERROR] after scores not found: $AfterScores" -ForegroundColor Red
    exit 1
}

$lineageFactorForCompare = 0.05
if (Test-Path $CurrentConfig) {
    try {
        $cfg = Get-Content $CurrentConfig -Raw | ConvertFrom-Json
        if ($null -ne $cfg.lineage_factor) {
            $lineageFactorForCompare = [double]$cfg.lineage_factor
        }
    } catch {
        Write-Host "[WARN] Could not parse current config. fallback factor=0.05" -ForegroundColor Yellow
    }
}

Invoke-Step "Tune 1/2 Compare lineage effect" {
    python -m no_stall_ai.no_stall.research.compare_lineage_effect `
      --before $BeforeScores `
      --after $AfterScores `
      --lineage-factor $lineageFactorForCompare `
      --out $EffectReport
}

Invoke-Step "Tune 2/2 Update lineage factor config" {
    python -m no_stall_ai.no_stall.research.lineage_factor_tuner `
      --effect-report $EffectReport `
      --current-config $CurrentConfig `
      --out-config $OutConfig `
      --out-summary $OutSummary `
      --k $K
}

Write-Host "=== Lineage Factor Tuning Finished ==="

