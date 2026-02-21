# PowerShell起動スクリプト: mini_clarify_001
# 自動生成されたスクリプト - 手動編集可能

$env:MINI_ID = "mini_clarify_001"
$env:MINI_PORT = "8101"
$env:NOSTALL_URL = "http://127.0.0.1:8100"

Write-Host "============================================================"
Write-Host "Starting mini_clarify_001 on port 8101"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.mini_clarify_001:app `
    --host 127.0.0.1 `
    --port 8101 `
    --reload
