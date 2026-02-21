# ===============================
# START_THIRD_EVOLUTION.ps1
# ===============================

Write-Host "=== Third Evolution: Starting Commander ===" -ForegroundColor Cyan

# Change to NoStall AI directory
Set-Location "$PSScriptRoot"

# --- Set Environment Variables ---
$env:USE_ZERO_TOKEN_V2 = "true"
$env:USE_GFLOWNET = "true"
$env:GFLOWNET_POLICY = "adaptive"
$env:GFLOWNET_BRANCHES = "5"
$env:GFLOWNET_TEMPERATURE = "1.2"

Write-Host "[OK] Environment variables set." -ForegroundColor Green
Write-Host "  - USE_ZERO_TOKEN_V2: $env:USE_ZERO_TOKEN_V2" -ForegroundColor Gray
Write-Host "  - USE_GFLOWNET: $env:USE_GFLOWNET" -ForegroundColor Gray
Write-Host "  - GFLOWNET_POLICY: $env:GFLOWNET_POLICY" -ForegroundColor Gray
Write-Host "  - GFLOWNET_BRANCHES: $env:GFLOWNET_BRANCHES" -ForegroundColor Gray
Write-Host "  - GFLOWNET_TEMPERATURE: $env:GFLOWNET_TEMPERATURE" -ForegroundColor Gray
Write-Host ""
Write-Host "[RUN] Starting Commander..." -ForegroundColor Yellow
Write-Host "  (Press Ctrl+C to stop)" -ForegroundColor Gray
Write-Host ""

python -m uvicorn no_stall.commander:app --reload
