# ===============================
# LAUNCH_THIRD_EVOLUTION_FULL.ps1
# Third Evolution Full Launch Script
# ===============================

Write-Host "=== Third Evolution: Full Launch ===" -ForegroundColor Cyan

# Change to NoStall AI directory
Set-Location "$PSScriptRoot"

# --- Set Environment Variables for Third Evolution ---
$env:USE_ZERO_TOKEN_V2 = "true"
$env:USE_GFLOWNET = "true"
$env:GFLOWNET_POLICY = "adaptive"
$env:GFLOWNET_BRANCHES = "5"
$env:GFLOWNET_TEMPERATURE = "1.2"
$env:FORCE_DISABLE_PARALLEL = "false"  # Enable parallel exploration

Write-Host "[OK] Environment variables set for Third Evolution." -ForegroundColor Green
Write-Host "  - USE_ZERO_TOKEN_V2: $env:USE_ZERO_TOKEN_V2" -ForegroundColor Gray
Write-Host "  - USE_GFLOWNET: $env:USE_GFLOWNET" -ForegroundColor Gray
Write-Host "  - GFLOWNET_POLICY: $env:GFLOWNET_POLICY" -ForegroundColor Gray
Write-Host "  - FORCE_DISABLE_PARALLEL: $env:FORCE_DISABLE_PARALLEL" -ForegroundColor Gray
Write-Host ""

# --- Launch All Services ---
Write-Host "[RUN] Launching all services..." -ForegroundColor Yellow
Write-Host ""

python -m no_stall.scripts.launch_all




