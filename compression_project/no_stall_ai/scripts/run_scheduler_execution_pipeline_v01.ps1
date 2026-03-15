param(
    [string]$RepoRoot = "",
    [string]$RuntimeMode = "dry-run",
    [string]$ManifestPath = "no_stall/research/sensors/output/execution_manifest_v01.ndjson",
    [string]$LogPath = "no_stall/research/sensors/output/execution_pipeline_v01.log",
    [string]$LockPath = "no_stall/research/sensors/output/execution_pipeline_v01.lock"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($RepoRoot)) {
    $RepoRoot = Split-Path -Parent $PSScriptRoot
}
$RepoRoot = (Resolve-Path $RepoRoot).Path

$resolvedManifest = if ([System.IO.Path]::IsPathRooted($ManifestPath)) { $ManifestPath } else { Join-Path $RepoRoot $ManifestPath }
$resolvedLog = if ([System.IO.Path]::IsPathRooted($LogPath)) { $LogPath } else { Join-Path $RepoRoot $LogPath }
$resolvedLock = if ([System.IO.Path]::IsPathRooted($LockPath)) { $LockPath } else { Join-Path $RepoRoot $LockPath }

$manifestDir = Split-Path -Parent $resolvedManifest
$logDir = Split-Path -Parent $resolvedLog
$lockDir = Split-Path -Parent $resolvedLock
New-Item -ItemType Directory -Force -Path $manifestDir | Out-Null
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
New-Item -ItemType Directory -Force -Path $lockDir | Out-Null

if (Test-Path $resolvedLock) {
    Write-Host "[execution-pipeline] skipped_due_to_lock"
    Write-Host "lock_path=$resolvedLock"
    exit 0
}

try {
    New-Item -ItemType File -Path $resolvedLock -Force | Out-Null
    $timestamp = (Get-Date).ToUniversalTime().ToString("o")
    $line = "[{0}] start runtime_mode={1} manifest={2}" -f $timestamp, $RuntimeMode, $resolvedManifest
    Add-Content -Path $resolvedLog -Value $line -Encoding UTF8

    Push-Location $RepoRoot
    try {
        python -m no_stall_ai.no_stall.research.sensors.run_scheduler_queue_to_execution_result_v01 `
          --runtime-mode $RuntimeMode `
          --manifest-path $resolvedManifest 2>&1 | Tee-Object -FilePath $resolvedLog -Append
        if ($LASTEXITCODE -ne 0) {
            throw "execution pipeline failed: exit=$LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }

    $finishTimestamp = (Get-Date).ToUniversalTime().ToString("o")
    $finishLine = "[{0}] finish runtime_mode={1}" -f $finishTimestamp, $RuntimeMode
    Add-Content -Path $resolvedLog -Value $finishLine -Encoding UTF8
} finally {
    if (Test-Path $resolvedLock) {
        Remove-Item -Path $resolvedLock -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "[execution-pipeline] completed"
Write-Host "repo_root=$RepoRoot"
Write-Host "runtime_mode=$RuntimeMode"
Write-Host "manifest_path=$resolvedManifest"
Write-Host "log_path=$resolvedLog"
