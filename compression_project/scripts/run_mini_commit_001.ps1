# PowerShell起動スクリプト: mini_commit_001
# 自動生成されたスクリプト - 手動編集可能

$env:MINI_ID = "mini_commit_001"
$env:MINI_PORT = "8011"
$env:NOSTALL_URL = "http://127.0.0.1:8100"

Write-Host "============================================================"
Write-Host "Starting mini_commit_001 on port 8011"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.mini_commit_001:app `
    --host 127.0.0.1 `
    --port 8011
