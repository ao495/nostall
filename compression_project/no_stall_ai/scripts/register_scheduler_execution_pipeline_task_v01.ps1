param(
    [string]$TaskName = "NoStall_SchedulerExecutionPipeline_v01",
    [string]$ScriptPath = "scripts/run_scheduler_execution_pipeline_v01.ps1",
    [string]$RepoRoot = "",
    [string]$RuntimeMode = "dry-run",
    [string]$ManifestPath = "no_stall/research/sensors/output/execution_manifest_v01.ndjson",
    [string]$LogPath = "no_stall/research/sensors/output/execution_pipeline_v01.log",
    [string]$StartTime = "02:00",
    [int]$IntervalHours = 24,
    [string]$User = "SYSTEM",
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    $RepoRoot = Split-Path -Parent $PSScriptRoot
}
$RepoRoot = (Resolve-Path $RepoRoot).Path

$resolvedScriptPath = if ([System.IO.Path]::IsPathRooted($ScriptPath)) {
    $ScriptPath
} else {
    Join-Path $RepoRoot $ScriptPath
}
$resolvedScriptPath = (Resolve-Path $resolvedScriptPath).Path

if ($IntervalHours -lt 1) {
    throw "IntervalHours must be >= 1."
}

$powershellExe = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
$argument = "-NoProfile -ExecutionPolicy Bypass -File `"$resolvedScriptPath`" -RepoRoot `"$RepoRoot`" -RuntimeMode `"$RuntimeMode`" -ManifestPath `"$ManifestPath`" -LogPath `"$LogPath`""
$action = New-ScheduledTaskAction -Execute $powershellExe -Argument $argument -WorkingDirectory $RepoRoot

if ($IntervalHours -ge 24) {
    $trigger = New-ScheduledTaskTrigger -Daily -At $StartTime
} else {
    $trigger = New-ScheduledTaskTrigger -Daily -At $StartTime `
        -RepetitionInterval (New-TimeSpan -Hours $IntervalHours) `
        -RepetitionDuration (New-TimeSpan -Days 1)
}

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 12)

if ($Force) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($null -ne $existing) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    }
}

if ($User -eq "SYSTEM") {
    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -User "SYSTEM" `
        -RunLevel Highest `
        -Force | Out-Null
} else {
    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -User $User `
        -RunLevel Highest `
        -Force | Out-Null
}

Write-Host "[scheduler-execution-task] registered"
Write-Host "task_name=$TaskName"
Write-Host "script_path=$resolvedScriptPath"
Write-Host "repo_root=$RepoRoot"
Write-Host "runtime_mode=$RuntimeMode"
Write-Host "manifest_path=$ManifestPath"
Write-Host "log_path=$LogPath"
Write-Host "start_time=$StartTime"
Write-Host "interval_hours=$IntervalHours"
Write-Host "user=$User"
