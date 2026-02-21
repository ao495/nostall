# ===============================================
# Mini Behavior Pipeline (Week4-A)
# Steps:
#   1. Collect behavior telemetry
#   2. Build behavior dashboard
#   3. Build research center
#   4. Rotate logs (optional)
# ===============================================

param(
    [string]$BehaviorLog = "no_stall/mini_behavior/mini_behavior_log.jsonl",
    [string]$BehaviorDashboardHtml = "no_stall/mini_behavior/dashboard/behavior_dashboard.html",
    [string]$BehaviorDashboardJson = "no_stall/mini_behavior/dashboard/behavior_data.json",
    [string]$SourceJsonl = "",
    [string]$MiniId = "",
    [int]$Samples = 20,
    [int]$MaxLines = 10000,
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Invoke-Step {
    param(
        [string]$Title,
        [scriptblock]$Body
    )
    Write-Host "=== $Title ==="
    & $Body
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

$collectCmd = "python no_stall/mini_behavior/behavior_tracker.py --out `"$BehaviorLog`" --samples $Samples"
if ($SourceJsonl -ne "") {
    $collectCmd += " --source-jsonl `"$SourceJsonl`""
}
if ($MiniId -ne "") {
    $collectCmd += " --mini-id `"$MiniId`""
}

Invoke-Step "MiniBehavior 1/4 Collect behavior logs" {
    Invoke-Expression $collectCmd
}

Invoke-Step "MiniBehavior 2/4 Build behavior dashboard" {
    python no_stall/mini_behavior/build_behavior_dashboard.py `
        --input $BehaviorLog `
        --output-html $BehaviorDashboardHtml `
        --output-json $BehaviorDashboardJson
}

Invoke-Step "MiniBehavior 3/4 Build research center" {
    python no_stall/dashboard/build_research_center.py `
        --behavior-dashboard $BehaviorDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== [MiniBehavior 4/4] Log rotation ==="
if (Test-Path $BehaviorLog) {
    $lineCount = (Get-Content $BehaviorLog | Measure-Object -Line).Lines
    if ($lineCount -gt $MaxLines) {
        Write-Host "Rotating behavior logs... (>$MaxLines lines)"
        $last = Get-Content $BehaviorLog | Select-Object -Last $MaxLines
        Set-Content -Path $BehaviorLog -Value $last -Encoding UTF8
    }
}
Write-Host "=== Mini Behavior Pipeline Finished ==="
