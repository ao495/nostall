# PowerShell起動スクリプト: test_runner_mini
# NoStall Test Runner Mini Service - クラスタテスト実行サービス

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:MINI_ID = "test_runner_mini"
$env:MINI_PORT = "8308"

Write-Host "============================================================"
Write-Host "Starting NoStall Test Runner Mini on port 8308"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.test_runner_mini:app `
    --host 127.0.0.1 `
    --port 8308 `
    --reload

