# ===============================================
# Mini Math Research Pipeline (Week3 Step3)
# Nightly autonomous research loop
#
# Steps:
#   1. Generate sequences
#   2. Run math_explorer.py
#   3. Build math dashboard
#   4. Rotate logs (optional)
# ===============================================

param(
    [string]$OutJsonl = "no_stall/mini_math/mini_math_results.jsonl",
    [string]$DashboardHtml = "no_stall/mini_math/dashboard/math_research_dashboard.html",
    [string]$DashboardJson = "no_stall/mini_math/dashboard/math_research_data.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json",
    [int]$SequenceCount = 12,
    [int]$MaxValue = 200,
    [int]$Length = 12,
    [int]$MaxLines = 5000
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

Write-Host "=== [MiniMath 1/4] Generating sequences ==="
$sequences = @()
for ($i = 0; $i -lt $SequenceCount; $i++) {
    $seq = @()
    for ($j = 0; $j -lt $Length; $j++) {
        $seq += Get-Random -Minimum 0 -Maximum $MaxValue
    }
    $sequences += ($seq -join ",")
}
Write-Host "Generated $($sequences.Count) sequences."

Invoke-Step "MiniMath 2/4 Running math_explorer" {
    foreach ($s in $sequences) {
        python no_stall/mini_math/math_explorer.py `
            --sequence "$s" `
            --out $OutJsonl
    }
}

Invoke-Step "MiniMath 3/4 Build dashboard" {
    python no_stall/mini_math/build_math_dashboard.py `
        --input $OutJsonl `
        --output-html $DashboardHtml `
        --output-json $DashboardJson
}

Invoke-Step "MiniMath 4/5 Build research center" {
    python no_stall/dashboard/build_research_center.py `
        --math-dashboard $DashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== [MiniMath 5/5] Log rotation (optional) ==="
if (Test-Path $OutJsonl) {
    $lineCount = (Get-Content $OutJsonl | Measure-Object -Line).Lines
    if ($lineCount -gt $MaxLines) {
        Write-Host "Rotating logs... (>$MaxLines lines)"
        $last = Get-Content $OutJsonl | Select-Object -Last $MaxLines
        Set-Content -Path $OutJsonl -Value $last -Encoding UTF8
    }
}

Write-Host "Log rotation complete."
Write-Host "=== Mini Math Pipeline Finished ==="
