# PowerShell起動スクリプト: shadow_commander
# NoStall Shadow Commander - 影の司令塔 + バッファ + 監視役

# プロジェクトルートに移動
cd $PSScriptRoot\..

$env:SHADOW_COMMANDER_PORT = "8202"

Write-Host "============================================================"
Write-Host "Starting NoStall Shadow Commander on port 8202"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.shadow_commander:app `
    --host 127.0.0.1 `
    --port 8202 `
    --reload













