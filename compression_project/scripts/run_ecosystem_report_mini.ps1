# PowerShell起動スクリプト: ecosystem_report_mini
# Ecosystem Report Mini Service - プロジェクト健康状態レポート生成サービス

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:PROJECT_ROOT = $PWD.Path
$env:MINI_ID = "ecosystem_report_mini"
$env:MINI_PORT = "8303"

Write-Host "============================================================"
Write-Host "Starting Ecosystem Report Mini on port 8303"
Write-Host "Project Root: $env:PROJECT_ROOT"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.ecosystem_report_mini:app `
    --host 127.0.0.1 `
    --port 8303 `
    --reload













