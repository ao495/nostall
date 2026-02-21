# PowerShell起動スクリプト: log_curator_mini
# NoStall Log Curator Mini Service - クラスタログ集計・分析サービス

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:MINI_ID = "log_curator_mini"
$env:MINI_PORT = "8306"

Write-Host "============================================================"
Write-Host "Starting NoStall Log Curator Mini on port 8306"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.log_curator_mini:app `
    --host 127.0.0.1 `
    --port 8306 `
    --reload

