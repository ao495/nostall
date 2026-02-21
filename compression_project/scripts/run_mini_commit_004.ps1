# PowerShell起動スクリプト: mini_commit_004
# 自動生成されたスクリプト - 手動編集可能

$env:MINI_ID = "mini_commit_004"
$env:MINI_PORT = "8014"
$env:NOSTALL_URL = "http://127.0.0.1:8100"

Write-Host "============================================================"
Write-Host "Starting mini_commit_004 on port 8014"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.mini_commit_004:app `
    --host 127.0.0.1 `
    --port 8014
