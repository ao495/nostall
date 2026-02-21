# NoStall Commander - Startup Script (UTF-8 Safe)
chcp 65001 | Out-Null

Write-Host "============================================================"
Write-Host "Starting NoStall Commander on port 8200"
Write-Host "============================================================"

# Disable parallel input injection unless required
$env:NOSTALL_PARALLEL = "0"

# Move to project root
cd $PSScriptRoot\..

# Launch Commander via uvicorn
uvicorn no_stall_ai.no_stall.commander:app `
    --host 127.0.0.1 `
    --port 8200 `
    --reload
