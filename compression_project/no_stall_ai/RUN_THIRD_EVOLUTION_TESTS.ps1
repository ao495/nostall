# ===============================
# RUN_THIRD_EVOLUTION_TESTS.ps1
# ===============================

Write-Host "=== Third Evolution: Starting Data Collection ===" -ForegroundColor Cyan

# Change to NoStall AI directory
Set-Location "$PSScriptRoot"

# --- Set Environment Variables ---
$env:USE_ZERO_TOKEN_V2 = "true"
$env:USE_GFLOWNET = "true"
$env:GFLOWNET_POLICY = "adaptive"
$env:GFLOWNET_BRANCHES = "5"
$env:GFLOWNET_TEMPERATURE = "1.2"

Write-Host "[OK] Environment variables set." -ForegroundColor Green

# --- Run Tests ---
Write-Host "[RUN] Executing test_wave1_suite.py..." -ForegroundColor Yellow

python test_wave1_suite.py --repeat 5 --snapshot

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] test_wave1_suite.py execution failed." -ForegroundColor Red
    exit 1
}

Write-Host "[OK] Data collection completed." -ForegroundColor Green
