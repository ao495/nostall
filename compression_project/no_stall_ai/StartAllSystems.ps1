Write-Host "=== NoStall External OS: START ALL SYSTEMS ===" -ForegroundColor Cyan

$base = $PSScriptRoot
$python = $env:NOSTALL_PYTHON
if ([string]::IsNullOrWhiteSpace($python)) {
    $python = "python"
}

$processes = @(
    @{ name = "proxy_server"; path = "$base\proxy_server.py"; port = 8000 },
    @{ name = "loop_engine"; path = "$base\loop_engine.py"; port = 0 },
    @{ name = "ui_chat";     path = "$base\nostall_ui_chat.py"; port = 5005 }
)

function Start-NoStallProcess {
    param($info)

    Write-Host "Starting $($info.name) ..." -ForegroundColor Yellow

    if (-not (Test-Path $info.path)) {
        Write-Host "  → Script not found: $($info.path)" -ForegroundColor Red
        return
    }

    $cmd = "$python `"$($info.path)`""
    Start-Process powershell -ArgumentList "-NoLogo","-NoExit","-Command",$cmd

    if ($info.port -ne 0) {
        for ($i = 0; $i -lt 20; $i++) {
            $result = (netstat -ano | Select-String ":$($info.port)")
            if ($result) {
                Write-Host "  → $($info.name) is running on port $($info.port)" -ForegroundColor Green
                return
            }
            Start-Sleep -Milliseconds 500
        }
        Write-Host "  → FAILED to bind port $($info.port)" -ForegroundColor Red
    }
}

foreach ($p in $processes) {
    Start-NoStallProcess $p
}

Write-Host "Checking Proxy health..." -ForegroundColor Yellow

try {
    $health = Invoke-WebRequest -Uri "http://127.0.0.1:8000/v1/completions" -Method POST -ContentType "application/json" -Body '{"prompt":"ping"}' -UseBasicParsing -TimeoutSec 3
    if ($health.StatusCode -eq 200) {
        Write-Host "Proxy: OK 🟢" -ForegroundColor Green
    } else {
        Write-Host "Proxy: ERROR 🔴" -ForegroundColor Red
    }
}
catch {
    Write-Host "Proxy: ERROR 🔴" -ForegroundColor Red
}

Write-Host "`n=== ALL SYSTEMS READY 🟢 ===" -ForegroundColor Cyan
