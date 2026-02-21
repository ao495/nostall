# ===============================
# GENERATE_THIRD_EVOLUTION_REPORT.ps1
# ===============================

Write-Host "=== Third Evolution: Generating Report ===" -ForegroundColor Cyan

# Change to NoStall AI directory
Set-Location "$PSScriptRoot"

# --- Generate Report ---
Write-Host "[RUN] Running system check..." -ForegroundColor Yellow

python run_system_check.py

if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Report generation failed." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[OK] Report generated successfully." -ForegroundColor Green
Write-Host ""

# --- Find Latest Report ---
$reportDir = Join-Path $PSScriptRoot "verification_reports"
if (Test-Path $reportDir) {
    $latestReport = Get-ChildItem $reportDir -Filter "*.md" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($latestReport) {
        Write-Host "Latest report: $($latestReport.FullName)" -ForegroundColor Green
        Write-Host ""
        Write-Host "Please check the following sections:" -ForegroundColor Yellow
        Write-Host "  - GFlowNet exploration count" -ForegroundColor Gray
        Write-Host "  - Exploration success rate" -ForegroundColor Gray
        Write-Host "  - Average branches per exploration" -ForegroundColor Gray
        Write-Host "  - Average branch score" -ForegroundColor Gray
        Write-Host "  - ZeroToken v2 reduction rate" -ForegroundColor Gray
        Write-Host "  - Self-Correct success rate" -ForegroundColor Gray
        Write-Host ""
    } else {
        Write-Host "[WARNING] No report files found." -ForegroundColor Yellow
    }
} else {
    Write-Host "[WARNING] Report directory not found." -ForegroundColor Yellow
}
