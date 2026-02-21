# PowerShell起動スクリプト: mini_scout_001
# Scout Mini（探索係）の起動スクリプト

$env:MINI_ID = "mini_scout_001"
$env:MINI_PORT = "8110"
$env:NOSTALL_URL = "http://127.0.0.1:8100"

Write-Host "============================================================"
Write-Host "Starting mini_scout_001 (Scout Mini) on port 8110"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.mini_scout_001:app `
    --host 127.0.0.1 `
    --port 8110 `
    --reload












