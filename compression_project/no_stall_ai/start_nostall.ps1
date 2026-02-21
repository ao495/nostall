Write-Host "Starting NoStall OS services..."
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $base ".venv\Scripts\python.exe"
$pythonExe = if (Test-Path $venvPython) { $venvPython } else { "python" }
Write-Host "Using Python interpreter: $pythonExe"
$logDir = Join-Path $base "nostall_os\service_logs"
if (-not (Test-Path $logDir)) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}

function Launch-Service([string]$command, [string]$label) {
    $safeLabel = ($label -replace '[^a-zA-Z0-9_-]', '_')
    $dateTag = Get-Date -Format "yyyyMMdd"
    $logPath = Join-Path $logDir "${safeLabel}_${dateTag}.log"
    $header = "=== {0} [{1}] start ===" -f (Get-Date -Format o), $label

    Write-Host "[${label}] Launching: $command"
    Write-Host "[${label}] Log file: $logPath"

    # Avoid quoting issues by sending the full child script via -EncodedCommand.
    $baseEsc = $base.Replace("'", "''")
    $logPathEsc = $logPath.Replace("'", "''")
    $labelEsc = $label.Replace("'", "''")
    $headerEsc = $header.Replace("'", "''")
    $scriptTemplate = @'
Set-Location -LiteralPath '{0}'
$logPath = '{1}'
$header = '{2}'
$header | Out-File -FilePath $logPath -Append -Encoding utf8
Write-Host '[{3}] Logging to: {1}'
& {4} 2>&1 | Tee-Object -FilePath $logPath -Append
'@
    $childScript = $scriptTemplate -f $baseEsc, $logPathEsc, $headerEsc, $labelEsc, $command
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($childScript))

    Start-Process powershell -ArgumentList "-NoExit", "-EncodedCommand", $encoded
}

Launch-Service "`"$pythonExe`" no_stall/commander_enhanced.py" "Commander"
Launch-Service "`"$pythonExe`" nostall_ui_chat.py" "Mirror UI"
Launch-Service "`"$pythonExe`" driver_os_bootstrap.py --skip-tests" "Driver OS"
Launch-Service "`"$pythonExe`" loop_engine.py" "Loop Engine"
Launch-Service "`"$pythonExe`" heal_daemon.py" "Self-Heal Daemon"

Write-Host "All NoStall services launched."
