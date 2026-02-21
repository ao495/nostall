# PowerShell起動スクリプト: health_mini
# NoStall Health Mini Service - クラスタ健康状態監視サービス

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:MINI_ID = "health_mini"
$env:MINI_PORT = "8307"

Write-Host "============================================================"
Write-Host "Starting NoStall Health Mini on port 8307"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.health_mini:app `
    --host 127.0.0.1 `
    --port 8307 `
    --reload

