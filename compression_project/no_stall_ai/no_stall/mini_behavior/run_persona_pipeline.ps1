# ===============================================
# Mini Persona Pipeline (Week4-B)
# Steps:
#   1. Build mini persona model
#   2. Build persona dashboard
#   3. Build research center
#   4. Rotate persona history (optional)
# ===============================================

param(
    [string]$BehaviorLog = "no_stall/mini_behavior/mini_behavior_log.jsonl",
    [string]$PersonaJson = "no_stall/mini_behavior/persona_profiles.json",
    [string]$PersonaHistoryJsonl = "no_stall/mini_behavior/persona_history.jsonl",
    [string]$PersonaDashboardHtml = "no_stall/mini_behavior/dashboard/persona_dashboard.html",
    [string]$PersonaDashboardJson = "no_stall/mini_behavior/dashboard/persona_data.json",
    [int]$MaxHistoryLines = 10000,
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

Invoke-Step "Persona 1/4 Build persona model" {
    python no_stall/mini_behavior/mini_persona_model.py `
        --input $BehaviorLog `
        --output $PersonaJson `
        --history-jsonl $PersonaHistoryJsonl
}

Invoke-Step "Persona 2/4 Build persona dashboard" {
    python no_stall/mini_behavior/build_persona_dashboard.py `
        --profile-json $PersonaJson `
        --history-jsonl $PersonaHistoryJsonl `
        --output-html $PersonaDashboardHtml `
        --output-json $PersonaDashboardJson
}

Invoke-Step "Persona 3/4 Build research center" {
    python no_stall/dashboard/build_research_center.py `
        --persona-dashboard $PersonaDashboardHtml `
        --output-html $ResearchCenterHtml `
        --output-meta $ResearchCenterMeta
}

Write-Host "=== [Persona 4/4] History rotation ==="
if (Test-Path $PersonaHistoryJsonl) {
    $lineCount = (Get-Content $PersonaHistoryJsonl | Measure-Object -Line).Lines
    if ($lineCount -gt $MaxHistoryLines) {
        Write-Host "Rotating persona history... (>$MaxHistoryLines lines)"
        $last = Get-Content $PersonaHistoryJsonl | Select-Object -Last $MaxHistoryLines
        Set-Content -Path $PersonaHistoryJsonl -Value $last -Encoding UTF8
    }
}
Write-Host "=== Persona Pipeline Finished ==="
