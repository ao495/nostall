# PowerShell起動スクリプト: mini_commit_003
# 自動生成されたスクリプト - 手動編集可能

$env:MINI_ID = "mini_commit_003"
$env:MINI_PORT = "8013"
$env:NOSTALL_URL = "http://127.0.0.1:8100"

Write-Host "============================================================"
Write-Host "Starting mini_commit_003 on port 8013"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.mini_commit_003:app `
    --host 127.0.0.1 `
    --port 8013
