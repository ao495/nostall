# PowerShell起動スクリプト: hub
# NoStall Hub API の起動スクリプト

# UTF-8 環境に統一（文字化け対策）
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 | Out-Null

Write-Host "============================================================"
Write-Host "Starting NoStall Hub API on port 8100"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.hub_api:app `
    --host 127.0.0.1 `
    --port 8100

