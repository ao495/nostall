# PowerShell起動スクリプト: auto_clean_mini
# Auto Clean Mini Service - 自動ファイル整理サービス

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:PROJECT_ROOT = $PWD.Path
$env:MINI_ID = "auto_clean_mini"
$env:MINI_PORT = "8305"

Write-Host "============================================================"
Write-Host "Starting Auto Clean Mini on port 8305"
Write-Host "Project Root: $env:PROJECT_ROOT"
Write-Host "WARNING: This service can move files. Use dry_run=true first!"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.auto_clean_mini:app `
    --host 127.0.0.1 `
    --port 8305 `
    --reload













