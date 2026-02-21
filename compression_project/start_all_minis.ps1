# ================================
# NoStall Mini Starter (python -m版)
# ================================

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Write-Host "=== Starting NoStall Mini Network ==="

$projectRoot = "C:\Users\kuron\Desktop\gemini_test\compression_project"
Set-Location $projectRoot

$python = "python"
$version = & $python --version
Write-Host "[OK] Python detected: $version"

function Start-Mini {
    param(
        [string]$title,
        [string]$cmd
    )
    Write-Host ("Launching: {0} ..." -f $title)
    Start-Process powershell -ArgumentList "-NoExit", "-Command $cmd"
}

Start-Mini "Commander (8200)" "cd '$projectRoot'; python -m uvicorn no_stall_ai.no_stall.commander:app --host 127.0.0.1 --port 8200 --reload"
Start-Sleep -Seconds 3

Start-Mini "ClarifyMini (8301)" "cd '$projectRoot'; python -m uvicorn no_stall_ai.no_stall.minis.clarify_mini.service:app --host 127.0.0.1 --port 8301 --reload"
Start-Sleep -Seconds 2

Start-Mini "CommitMini (8302)" "cd '$projectRoot'; python -m no_stall_ai.no_stall.commit_mini"
Start-Sleep -Seconds 2

Start-Mini "ExecutionMini (8303)" "cd '$projectRoot'; python -m uvicorn no_stall_ai.no_stall.minis.mini_execution.app:app --host 127.0.0.1 --port 8303 --reload"

Write-Host "=== All Mini and Commander processes started successfully ==="
Write-Host "Check each window for 'Uvicorn running on http://127.0.0.1:xxxx'"
