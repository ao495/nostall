# PowerShell起動スクリプト: router_mini
# Router Mini Service の起動スクリプト

$env:ROUTER_PORT = "8400"

Write-Host "============================================================"
Write-Host "Starting Router Mini Service on port 8400"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.router_mini:app `
    --host 127.0.0.1 `
    --port 8400














