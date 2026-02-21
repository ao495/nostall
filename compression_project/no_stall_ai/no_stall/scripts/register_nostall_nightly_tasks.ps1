# ===============================================
# Register NoStall Nightly 7-Line Tasks
# ===============================================

param(
    [string]$RepoRoot = "",
    [string]$Prefix = "NoStall",
    [string]$ApiTime = "03:00",
    [string]$MathTime = "03:40",
    [string]$BehaviorTime = "04:10",
    [string]$PersonaTime = "04:30",
    [string]$CorrelationTime = "05:00",
    [string]$ConceptTime = "05:40",
    [string]$CausalTime = "06:00"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Resolve-RepoRoot {
    param([string]$InputRoot)
    if ($InputRoot -and $InputRoot.Trim() -ne "") {
        return (Resolve-Path $InputRoot).Path
    }
    # This script is expected at: no_stall/scripts/register_nostall_nightly_tasks.ps1
    $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
    $noStallDir = Split-Path -Parent $scriptDir
    return (Split-Path -Parent $noStallDir)
}

function Assert-File {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        throw "Required pipeline not found: $Path"
    }
}

function Register-Task {
    param(
        [string]$TaskName,
        [string]$ScriptPath,
        [string]$StartTime
    )
    $taskRun = "powershell.exe -ExecutionPolicy Bypass -File `"$ScriptPath`""
    schtasks /create /tn $TaskName /tr $taskRun /sc daily /st $StartTime /f | Out-Null
    Write-Host "[OK] $TaskName @ $StartTime"
}

$root = Resolve-RepoRoot -InputRoot $RepoRoot

$apiScript = Join-Path $root "no_stall\ab_test\run_api_law_pipeline.ps1"
$mathScript = Join-Path $root "no_stall\mini_math\run_mini_math_pipeline.ps1"
$behaviorScript = Join-Path $root "no_stall\mini_behavior\run_mini_behavior_pipeline.ps1"
$personaScript = Join-Path $root "no_stall\mini_behavior\run_persona_pipeline.ps1"
$correlationScript = Join-Path $root "no_stall\research\run_correlation_pipeline.ps1"
$conceptScript = Join-Path $root "no_stall\concept_digger\run_concept_digger_pipeline.ps1"
$causalScript = Join-Path $root "no_stall\research\run_causal_adoption_pipeline.ps1"

Assert-File $apiScript
Assert-File $mathScript
Assert-File $behaviorScript
Assert-File $personaScript
Assert-File $correlationScript
Assert-File $conceptScript
Assert-File $causalScript

Write-Host "=== Register NoStall Nightly Tasks ==="
Write-Host "Repo root: $root"

Register-Task -TaskName "${Prefix}_ApiLaw" -ScriptPath $apiScript -StartTime $ApiTime
Register-Task -TaskName "${Prefix}_MiniMath" -ScriptPath $mathScript -StartTime $MathTime
Register-Task -TaskName "${Prefix}_MiniBehavior" -ScriptPath $behaviorScript -StartTime $BehaviorTime
Register-Task -TaskName "${Prefix}_Persona" -ScriptPath $personaScript -StartTime $PersonaTime
Register-Task -TaskName "${Prefix}_Correlation" -ScriptPath $correlationScript -StartTime $CorrelationTime
Register-Task -TaskName "${Prefix}_ConceptDigger" -ScriptPath $conceptScript -StartTime $ConceptTime
Register-Task -TaskName "${Prefix}_CausalAdoption" -ScriptPath $causalScript -StartTime $CausalTime

Write-Host "=== Done ==="
Write-Host "Check example:"
Write-Host "schtasks /query /tn `"${Prefix}_ApiLaw`" /v /fo list"
