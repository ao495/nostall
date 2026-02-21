param(
    [int]$Count = 8,
    [int]$SleepMs = 500,
    [int]$PerCycleTimeoutSec = 420,
    [int]$PollMs = 1000,
    [switch]$EnablePhase4Mild,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$env:NOSTALL_FORCE_CLOUD_DEGRADED = "1"
if ($EnablePhase4Mild) {
    $env:NOSTALL_PHASE4_MILD = "1"
} else {
    $env:NOSTALL_PHASE4_MILD = "0"
}

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".venv\Scripts\python.exe"
$runner = Join-Path $root "run_parallel_cycle.py"
$statePath = Join-Path $root "nostall_os\state\learning_state.json"

if (-not (Test-Path $python)) {
    throw "Python not found: $python"
}
if (-not (Test-Path $runner)) {
    throw "Runner not found: $runner"
}
if (-not (Test-Path $statePath)) {
    throw "State not found: $statePath"
}

function Get-ObservationCycleCount {
    param([string]$Path)
    try {
        $raw = Get-Content -Path $Path -Raw -Encoding UTF8
        $obj = $raw | ConvertFrom-Json
        return [int]($obj.observation_cycle_count)
    } catch {
        return -1
    }
}

function Get-ParallelLatest {
    param([string]$Root)
    $latestPath = Join-Path $Root "nostall_os\parallel_logs\parallel_latest.json"
    if (-not (Test-Path $latestPath)) {
        return $null
    }
    try {
        return (Get-Content -Path $latestPath -Raw -Encoding UTF8 | ConvertFrom-Json)
    } catch {
        return $null
    }
}

function Get-ResearchLatest {
    param([string]$Root)
    $latestPath = Join-Path $Root "nostall_os\parallel_logs\research_latest.json"
    if (-not (Test-Path $latestPath)) {
        return $null
    }
    try {
        return (Get-Content -Path $latestPath -Raw -Encoding UTF8 | ConvertFrom-Json)
    } catch {
        return $null
    }
}

function Get-ParallelTail {
    param(
        [string]$Root,
        [int]$Take
    )
    $stamp = Get-Date -Format "yyyyMMdd"
    $jsonlPath = Join-Path $Root ("nostall_os\parallel_logs\parallel_{0}.jsonl" -f $stamp)
    if (-not (Test-Path $jsonlPath)) {
        return @()
    }
    $lines = Get-Content -Path $jsonlPath -Encoding UTF8 | Where-Object { $_.Trim() -ne "" }
    if (-not $lines) {
        return @()
    }
    $tail = $lines | Select-Object -Last $Take
    $objs = @()
    foreach ($line in $tail) {
        try {
            $objs += ($line | ConvertFrom-Json)
        } catch {
            # ignore malformed lines
        }
    }
    return @($objs)
}

function Get-Avg {
    param([double[]]$Values)
    if (-not $Values -or $Values.Count -eq 0) {
        return $null
    }
    return (($Values | Measure-Object -Average).Average)
}

function Show-RunSummary {
    param(
        [string]$Root,
        [int]$Take
    )
    $rows = @(Get-ParallelTail -Root $Root -Take $Take)
    if (-not $rows -or $rows.Count -eq 0) {
        Write-Host "[run_8_cycles] summary: no jsonl rows found"
        return
    }

    $sigmas = @()
    $depths = @()
    $noOps = 0
    $timeouts = @{}
    $depthFloor = 0
    $deepAdaptive = 0
    $mildAuto = 0

    foreach ($row in $rows) {
        $syncSigma = 0.0
        try { $syncSigma = [double]$row.sync_sigma } catch {}
        $sigmas += $syncSigma

        $sf = $row.sync_field
        if ($sf) {
            try { $depths += [double]$sf.depth_score } catch {}
            try { if ([bool]$sf.local_error_fallback) { $noOps += 1 } } catch {}
            try { if ([bool]$sf.depth_floor_applied) { $depthFloor += 1 } } catch {}
            try { if ([bool]$sf.r_deep_adaptive_applied) { $deepAdaptive += 1 } } catch {}
            try { if ([bool]$sf.phase4_mild_auto_applied) { $mildAuto += 1 } } catch {}
            if ($sf.local_model_timeout_sec -ne $null) {
                $timeoutKey = [string]$sf.local_model_timeout_sec
                if (-not $timeouts.ContainsKey($timeoutKey)) { $timeouts[$timeoutKey] = 0 }
                $timeouts[$timeoutKey] += 1
            }
        }
    }

    $sigmaMin = ($sigmas | Measure-Object -Minimum).Minimum
    $sigmaMax = ($sigmas | Measure-Object -Maximum).Maximum
    $sigmaAvg = Get-Avg -Values $sigmas

    $depthMin = $null
    $depthAvg = $null
    $depthMax = $null
    if ($depths.Count -gt 0) {
        $depthMin = ($depths | Measure-Object -Minimum).Minimum
        $depthMax = ($depths | Measure-Object -Maximum).Maximum
        $depthAvg = Get-Avg -Values $depths
    }

    $timeoutDist = if ($timeouts.Keys.Count -gt 0) {
        ($timeouts.GetEnumerator() | Sort-Object Name | ForEach-Object { "{0}s={1}" -f $_.Name, $_.Value }) -join ", "
    } else {
        "(none)"
    }

    Write-Host ("[run_8_cycles] summary rows={0}" -f $rows.Count)
    Write-Host ("  sync_sigma: min={0:N4}, avg={1:N4}, max={2:N4}" -f $sigmaMin, $sigmaAvg, $sigmaMax)
    if ($depthMin -ne $null) {
        Write-Host ("  depth_score: min={0:N4}, avg={1:N4}, max={2:N4}" -f $depthMin, $depthAvg, $depthMax)
    } else {
        Write-Host "  depth_score: (none)"
    }
    Write-Host ("  no_op(local_error_fallback): {0}/{1}" -f $noOps, $rows.Count)
    Write-Host ("  timeout_distribution: {0}" -f $timeoutDist)
    Write-Host ("  depth_floor_applied: {0}/{1}" -f $depthFloor, $rows.Count)
    Write-Host ("  r_deep_adaptive_applied: {0}/{1}" -f $deepAdaptive, $rows.Count)
    Write-Host ("  phase4_mild_auto_applied: {0}/{1}" -f $mildAuto, $rows.Count)
}

Write-Host ("[run_8_cycles] root={0}" -f $root)
Write-Host ("[run_8_cycles] python={0}" -f $python)
Write-Host ("[run_8_cycles] runner={0}" -f $runner)
Write-Host ("[run_8_cycles] state={0}" -f $statePath)
Write-Host ("[run_8_cycles] count={0}, sleep_ms={1}, timeout_sec={2}, poll_ms={3}" -f $Count, $SleepMs, $PerCycleTimeoutSec, $PollMs)
Write-Host ("[run_8_cycles] phase4_mild={0}" -f $env:NOSTALL_PHASE4_MILD)

for ($i = 1; $i -le $Count; $i++) {
    Write-Host ("=== cycle {0}/{1} ===" -f $i, $Count)

    if ($DryRun) {
        Write-Host ("[dry-run] {0} {1}" -f $python, $runner)
        Start-Sleep -Milliseconds $SleepMs
        continue
    }

    $beforeCount = Get-ObservationCycleCount -Path $statePath
    $proc = Start-Process -FilePath $python -ArgumentList @($runner) -WorkingDirectory $root -PassThru
    $deadline = (Get-Date).AddSeconds($PerCycleTimeoutSec)
    $cycleCompleted = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds $PollMs
        $afterCount = Get-ObservationCycleCount -Path $statePath
        if ($afterCount -gt $beforeCount -and $beforeCount -ge 0) {
            $cycleCompleted = $true
            break
        }
        if ($proc.HasExited) {
            break
        }
    }

    if ($cycleCompleted) {
        Write-Host ("cycle {0}: state advanced ({1} -> {2})" -f $i, $beforeCount, (Get-ObservationCycleCount -Path $statePath))
        if (-not $proc.HasExited) {
            try {
                Stop-Process -Id $proc.Id -Force -ErrorAction Stop
            } catch {
                Write-Warning ("cycle {0}: completed but failed to stop pid={1}: {2}" -f $i, $proc.Id, $_.Exception.Message)
            }
        }
    } elseif (-not $proc.HasExited) {
        Write-Warning ("cycle {0}: timeout after {1}s (pid={2}), terminating process" -f $i, $PerCycleTimeoutSec, $proc.Id)
        try {
            Stop-Process -Id $proc.Id -Force -ErrorAction Stop
        } catch {
            Write-Warning ("cycle {0}: failed to kill pid={1}: {2}" -f $i, $proc.Id, $_.Exception.Message)
        }
    } else {
        Write-Host ("cycle {0}: exit_code={1}" -f $i, $proc.ExitCode)
    }

    Start-Sleep -Milliseconds $SleepMs
}

Write-Host "[run_8_cycles] done"
$latest = Get-ParallelLatest -Root $root
if ($latest -ne $null) {
    $sf = $latest.sync_field
    $timeoutSec = if ($sf -and $sf.local_model_timeout_sec -ne $null) { $sf.local_model_timeout_sec } else { "-" }
    $depthScore = if ($sf -and $sf.depth_score -ne $null) { $sf.depth_score } else { "-" }
    $noOpFlag = if ($sf -and $sf.local_error_fallback -ne $null) { [bool]$sf.local_error_fallback } else { $false }
    Write-Host ("[run_8_cycles] latest: sigma={0}, depth={1}, no_op={2}, timeout={3}s, cluster={4}" -f $latest.sync_sigma, $depthScore, $noOpFlag, $timeoutSec, $latest.cluster_label)
}
Show-RunSummary -Root $root -Take $Count
$research = Get-ResearchLatest -Root $root
if ($research -ne $null) {
    $phase5Recommend = $false
    $phase5Reason = ""
    $phase5Seq = ""
    try { $phase5Recommend = [bool]$research.phase5_recommend } catch {}
    try { $phase5Reason = [string]$research.phase5_reason } catch {}
    try { $phase5Seq = (($research.phase5_window_seq | ForEach-Object { [string]$_ }) -join ",") } catch {}
    if (-not $phase5Seq) { $phase5Seq = "-" }
    Write-Host ("[run_8_cycles] phase5_recommend={0} reason={1} window_seq=[{2}]" -f $phase5Recommend, $phase5Reason, $phase5Seq)
}
