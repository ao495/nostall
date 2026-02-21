# ===============================================
# register_nostall_tasks.ps1
# NoStall 67-line scheduler registration (daily)
# ===============================================

param(
    [string]$RepoRoot = "C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai",
    [switch]$DryRun,
    [switch]$Cleanup,
    [switch]$CleanupOnly,
    [switch]$Rebuild,
    [switch]$NoRegister
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function New-TaskSpec {
    param(
        [string]$Name,
        [string]$ScriptRelPath,
        [string]$Time,
        [string]$Arguments = ""
    )
    return [pscustomobject]@{
        Name = $Name
        ScriptRelPath = $ScriptRelPath
        Time = $Time
        Arguments = $Arguments
    }
}

function Register-NostallTask {
    param(
        [pscustomobject]$Spec,
        [string]$Root,
        [bool]$Dry
    )

    $scriptPath = Join-Path $Root $Spec.ScriptRelPath
    if (-not (Test-Path $scriptPath)) {
        Write-Host "[WARN] script not found, skipped: $scriptPath" -ForegroundColor Yellow
        return
    }

    $taskName = $Spec.Name
    $startTime = $Spec.Time
    $extraArgs = ""
    if ($Spec.PSObject.Properties.Name -contains "Arguments") {
        $extraArgs = [string]$Spec.Arguments
    }
    if ([string]::IsNullOrWhiteSpace($extraArgs)) {
        $taskRun = "powershell.exe -ExecutionPolicy Bypass -File `"$scriptPath`""
    } else {
        $taskRun = "powershell.exe -ExecutionPolicy Bypass -File `"$scriptPath`" $extraArgs"
    }

    $args = @(
        "/create",
        "/tn", $taskName,
        "/tr", $taskRun,
        "/sc", "daily",
        "/st", $startTime,
        "/f"
    )
    if ($Dry) {
        $parts = @()
        foreach ($a in $args) {
            if ($a -match "\s") {
                $parts += "`"$a`""
            } else {
                $parts += "$a"
            }
        }
        $joined = "schtasks " + ($parts -join " ")
        Write-Host "[DRYRUN] $joined"
        return
    }

    & schtasks $args | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] $taskName @ $startTime"
    } else {
        Write-Host "[ERROR] failed to register: $taskName" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

function Unregister-NostallTask {
    param(
        [pscustomobject]$Spec,
        [bool]$Dry
    )
    $taskName = $Spec.Name
    $args = @(
        "/delete",
        "/tn", $taskName,
        "/f"
    )
    if ($Dry) {
        $parts = @()
        foreach ($a in $args) {
            if ($a -match "\s") {
                $parts += "`"$a`""
            } else {
                $parts += "$a"
            }
        }
        $joined = "schtasks " + ($parts -join " ")
        Write-Host "[DRYRUN] $joined"
        return
    }

    & schtasks $args | Out-Null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] deleted $taskName"
    } else {
        # Task not found etc. should not abort cleanup.
        Write-Host "[INFO] skip delete $taskName (not found or already removed)"
    }
}

if (-not (Test-Path $RepoRoot)) {
    Write-Host "[ERROR] RepoRoot not found: $RepoRoot" -ForegroundColor Red
    exit 1
}

$tasks = @(
    (New-TaskSpec -Name "NoStall_ReasonerDailyReport" -ScriptRelPath "no_stall\research\run_reasoner_daily_report_pipeline.ps1" -Time "01:20"),
    (New-TaskSpec -Name "NoStall_RuleCandidateReport" -ScriptRelPath "no_stall\research\run_rule_candidate_pipeline.ps1" -Time "01:40"),
    (New-TaskSpec -Name "NoStall_RuleEvolution" -ScriptRelPath "no_stall\research\run_rule_evolution_pipeline.ps1" -Time "01:50"),
    (New-TaskSpec -Name "NoStall_MapViewer" -ScriptRelPath "no_stall\research\run_map_viewer_pipeline.ps1" -Time "17:00"),
    (New-TaskSpec -Name "NoStall_AttractorDashboard" -ScriptRelPath "no_stall\research\run_attractor_pipeline.ps1" -Time "16:20"),
    (New-TaskSpec -Name "NoStall_ZeroAPIDashboard" -ScriptRelPath "no_stall\research\run_zero_api_pipeline.ps1" -Time "16:25"),
    (New-TaskSpec -Name "NoStall_KernelRevision" -ScriptRelPath "no_stall\research\run_kernel_revision_pipeline.ps1" -Time "16:30"),
    (New-TaskSpec -Name "NoStall_StructureAutotune" -ScriptRelPath "no_stall\research\run_structure_weight_analysis_pipeline.ps1" -Time "02:00"),
    (New-TaskSpec -Name "NoStall_StructureAutotuneApply" -ScriptRelPath "no_stall\research\run_structure_weight_autotune_pipeline.ps1" -Time "02:10"),
    (New-TaskSpec -Name "NoStall_APILaw" -ScriptRelPath "no_stall\ab_test\run_api_law_pipeline.ps1" -Time "03:00"),
    (New-TaskSpec -Name "NoStall_MiniMath" -ScriptRelPath "no_stall\mini_math\run_mini_math_pipeline.ps1" -Time "03:40"),
    (New-TaskSpec -Name "NoStall_MiniBehavior" -ScriptRelPath "no_stall\mini_behavior\run_mini_behavior_pipeline.ps1" -Time "04:10"),
    (New-TaskSpec -Name "NoStall_Persona" -ScriptRelPath "no_stall\mini_behavior\run_persona_pipeline.ps1" -Time "04:30"),
    (New-TaskSpec -Name "NoStall_Correlation" -ScriptRelPath "no_stall\research\run_correlation_pipeline.ps1" -Time "05:00"),
    (New-TaskSpec -Name "NoStall_ConceptDigger" -ScriptRelPath "no_stall\concept_digger\run_concept_digger_pipeline.ps1" -Time "05:40"),
    (New-TaskSpec -Name "NoStall_CausalAdoption" -ScriptRelPath "no_stall\research\run_causal_adoption_pipeline.ps1" -Time "06:00"),
    (New-TaskSpec -Name "NoStall_HyperLaw" -ScriptRelPath "no_stall\research\run_hyper_law_pipeline.ps1" -Time "06:30"),
    (New-TaskSpec -Name "NoStall_LawLifecycle" -ScriptRelPath "no_stall\research\run_law_lifecycle_pipeline.ps1" -Time "06:50"),
    (New-TaskSpec -Name "NoStall_EvolutionTree" -ScriptRelPath "no_stall\research\run_evolution_tree_pipeline.ps1" -Time "07:10"),
    (New-TaskSpec -Name "NoStall_LineageFactorTuning" -ScriptRelPath "no_stall\research\run_lineage_factor_tuning.ps1" -Time "07:40"),
    (New-TaskSpec -Name "NoStall_HealthCheck" -ScriptRelPath "no_stall\research\run_health_pipeline.ps1" -Time "07:50"),
    (New-TaskSpec -Name "NoStall_AnomalyDriftCheck" -ScriptRelPath "no_stall\research\run_anomaly_pipeline.ps1" -Time "07:55"),
    (New-TaskSpec -Name "NoStall_SelfStabilizer" -ScriptRelPath "no_stall\research\run_self_stabilizer_pipeline.ps1" -Time "08:00"),
    (New-TaskSpec -Name "NoStall_DailyReport" -ScriptRelPath "no_stall\research\run_daily_research_report_pipeline.ps1" -Time "08:10"),
    (New-TaskSpec -Name "NoStall_InsightSynthesizer" -ScriptRelPath "no_stall\research\run_insight_pipeline.ps1" -Time "08:20"),
    (New-TaskSpec -Name "NoStall_InsightFeedback" -ScriptRelPath "no_stall\research\run_insight_feedback_pipeline.ps1" -Time "08:30" -Arguments "-Parallel -BatchSize 150 -MaxWorkers 4"),
    (New-TaskSpec -Name "NoStall_InsightLawStrength" -ScriptRelPath "no_stall\research\run_insight_law_strength_pipeline.ps1" -Time "08:40"),
    (New-TaskSpec -Name "NoStall_InsightLawDrift" -ScriptRelPath "no_stall\research\run_insight_law_drift_pipeline.ps1" -Time "08:50"),
    (New-TaskSpec -Name "NoStall_ConceptStarMap" -ScriptRelPath "no_stall\research\run_concept_starmap_pipeline.ps1" -Time "09:00"),
    (New-TaskSpec -Name "NoStall_InsightPriority" -ScriptRelPath "no_stall\research\run_insight_priority_pipeline.ps1" -Time "09:10"),
    (New-TaskSpec -Name "NoStall_InsightInjection" -ScriptRelPath "no_stall\research\run_insight_injection_pipeline.ps1" -Time "09:20"),
    (New-TaskSpec -Name "NoStall_InsightFlow" -ScriptRelPath "no_stall\research\run_insight_flow_pipeline.ps1" -Time "09:30"),
    (New-TaskSpec -Name "NoStall_InsightSteering" -ScriptRelPath "no_stall\research\run_insight_steering_pipeline.ps1" -Time "09:40"),
    (New-TaskSpec -Name "NoStall_CivilizationIndex" -ScriptRelPath "no_stall\research\run_civilization_index_pipeline.ps1" -Time "09:50"),
    (New-TaskSpec -Name "NoStall_CivilizationStabilizer" -ScriptRelPath "no_stall\research\run_civilization_stabilizer_pipeline.ps1" -Time "09:55"),
    (New-TaskSpec -Name "NoStall_CivilizationLattice" -ScriptRelPath "no_stall\research\run_civilization_lattice_pipeline.ps1" -Time "10:00"),
    (New-TaskSpec -Name "NoStall_CivilizationForecast" -ScriptRelPath "no_stall\research\run_civilization_forecast_pipeline.ps1" -Time "10:10"),
    (New-TaskSpec -Name "NoStall_CivilizationNavigation" -ScriptRelPath "no_stall\research\run_civilization_navigation_pipeline.ps1" -Time "10:20"),
    (New-TaskSpec -Name "NoStall_CivilizationActuator" -ScriptRelPath "no_stall\research\run_civilization_actuator_pipeline.ps1" -Time "10:30"),
    (New-TaskSpec -Name "NoStall_CivilizationAutoDrive" -ScriptRelPath "no_stall\research\run_civilization_autodrive_pipeline.ps1" -Time "10:40"),
    (New-TaskSpec -Name "NoStall_CivilizationJudge" -ScriptRelPath "no_stall\research\run_civilization_judge_pipeline.ps1" -Time "10:50"),
    (New-TaskSpec -Name "NoStall_CivilizationMetaSupervisor" -ScriptRelPath "no_stall\research\run_civilization_metasupervisor_pipeline.ps1" -Time "10:55"),
    (New-TaskSpec -Name "NoStall_CivilizationMetaPolicy" -ScriptRelPath "no_stall\research\run_civilization_metapolicy_pipeline.ps1" -Time "11:00"),
    (New-TaskSpec -Name "NoStall_CivilizationPolicyOrchestrator" -ScriptRelPath "no_stall\research\run_civilization_policy_orchestrator_pipeline.ps1" -Time "11:10"),
    (New-TaskSpec -Name "NoStall_CivilizationAlignmentKernel" -ScriptRelPath "no_stall\research\run_civilization_alignment_kernel_pipeline.ps1" -Time "11:20"),
    (New-TaskSpec -Name "NoStall_CivilizationMetaCausality" -ScriptRelPath "no_stall\research\run_civilization_meta_causality_pipeline.ps1" -Time "11:30"),
    (New-TaskSpec -Name "NoStall_CivilizationCausalDecision" -ScriptRelPath "no_stall\research\run_civilization_causal_decision_pipeline.ps1" -Time "11:40"),
    (New-TaskSpec -Name "NoStall_CivilizationMultiAgent" -ScriptRelPath "no_stall\research\run_civilization_multiagent_pipeline.ps1" -Time "11:50"),
    (New-TaskSpec -Name "NoStall_CivilizationAutoExecutor" -ScriptRelPath "no_stall\research\run_civilization_autoexecutor_pipeline.ps1" -Time "12:00"),
    (New-TaskSpec -Name "NoStall_CivilizationAutoFeedback" -ScriptRelPath "no_stall\research\run_civilization_autofeedback_pipeline.ps1" -Time "12:10"),
    (New-TaskSpec -Name "NoStall_CivilizationAdaptiveLoop" -ScriptRelPath "no_stall\research\run_civilization_adaptive_loop_pipeline.ps1" -Time "12:20"),
    (New-TaskSpec -Name "NoStall_CivilizationStructuralIntelligence" -ScriptRelPath "no_stall\research\run_civilization_structural_intelligence_pipeline.ps1" -Time "12:30"),
    (New-TaskSpec -Name "NoStall_CivilizationStructuralEvolution" -ScriptRelPath "no_stall\research\run_civilization_structural_evolution_pipeline.ps1" -Time "12:40"),
    (New-TaskSpec -Name "NoStall_CivilizationStructuralCoherence" -ScriptRelPath "no_stall\research\run_civilization_structural_coherence_pipeline.ps1" -Time "12:50"),
    (New-TaskSpec -Name "NoStall_CivilizationStructuralField" -ScriptRelPath "no_stall\research\run_civilization_structural_field_pipeline.ps1" -Time "12:55"),
    (New-TaskSpec -Name "NoStall_CivilizationBehavioralDynamics" -ScriptRelPath "no_stall\research\run_civilization_behavioral_dynamics_pipeline.ps1" -Time "13:00"),
    (New-TaskSpec -Name "NoStall_CivilizationBehaviorEvolutionFeedback" -ScriptRelPath "no_stall\research\run_civilization_behavior_evolution_feedback_pipeline.ps1" -Time "13:10"),
    (New-TaskSpec -Name "NoStall_CivilizationMiniAdapter" -ScriptRelPath "no_stall\research\run_civilization_mini_adapter_pipeline.ps1" -Time "13:20"),
    (New-TaskSpec -Name "NoStall_CivilizationMultiFeedback" -ScriptRelPath "no_stall\research\run_civilization_mini_darwin_multifeedback_pipeline.ps1" -Time "13:30"),
    (New-TaskSpec -Name "NoStall_ParallelCivilizations" -ScriptRelPath "no_stall\research\run_parallel_civilizations_pipeline.ps1" -Time "13:40"),
    (New-TaskSpec -Name "NoStall_CivilizationDiversityCoherence" -ScriptRelPath "no_stall\research\run_civilization_diversity_coherence_pipeline.ps1" -Time "13:50"),
    (New-TaskSpec -Name "NoStall_CivilizationExternalConstraints" -ScriptRelPath "no_stall\research\run_civilization_external_constraints_pipeline.ps1" -Time "14:00"),
    (New-TaskSpec -Name "NoStall_CivilizationInternalAdaptation" -ScriptRelPath "no_stall\research\run_civilization_internal_adaptation_pipeline.ps1" -Time "14:10"),
    (New-TaskSpec -Name "NoStall_CivilizationMiniDarwinAdaptiveEvolution" -ScriptRelPath "no_stall\research\run_civilization_mini_darwin_adaptive_pipeline.ps1" -Time "14:20"),
    (New-TaskSpec -Name "NoStall_CivilizationMultiEnvironment" -ScriptRelPath "no_stall\research\run_civilization_multi_environment_pipeline.ps1" -Time "14:30"),
    (New-TaskSpec -Name "NoStall_CivilizationEnvironmentBranching" -ScriptRelPath "no_stall\research\run_civilization_environment_branching_pipeline.ps1" -Time "14:40"),
    (New-TaskSpec -Name "NoStall_CivilizationEnvironmentEvolution" -ScriptRelPath "no_stall\research\run_civilization_environment_evolution_pipeline.ps1" -Time "14:50"),
    (New-TaskSpec -Name "NoStall_CivilizationEnvironmentSpeciation" -ScriptRelPath "no_stall\research\run_civilization_environment_speciation_pipeline.ps1" -Time "14:55"),
    (New-TaskSpec -Name "NoStall_CivilizationCladeAdaptation" -ScriptRelPath "no_stall\research\run_civilization_clade_adaptation_pipeline.ps1" -Time "15:00"),
    (New-TaskSpec -Name "NoStall_CivilizationCladeSpecialization" -ScriptRelPath "no_stall\research\run_civilization_clade_specialization_pipeline.ps1" -Time "15:10"),
    (New-TaskSpec -Name "NoStall_CivilizationCladeInteraction" -ScriptRelPath "no_stall\research\run_civilization_clade_interaction_pipeline.ps1" -Time "15:20"),
    (New-TaskSpec -Name "NoStall_CivilizationCladeInteractionEvolution" -ScriptRelPath "no_stall\research\run_civilization_clade_interaction_evolution_pipeline.ps1" -Time "15:30"),
    (New-TaskSpec -Name "NoStall_CivilizationCoEvolution" -ScriptRelPath "no_stall\research\run_civilization_co_evolution_pipeline.ps1" -Time "15:40"),
    (New-TaskSpec -Name "NoStall_CivilizationCoEvolutionField" -ScriptRelPath "no_stall\research\run_civilization_co_evolution_field_pipeline.ps1" -Time "15:50"),
    (New-TaskSpec -Name "NoStall_CivilizationFieldConsolidation" -ScriptRelPath "no_stall\research\run_civilization_field_consolidation_pipeline.ps1" -Time "16:00"),
    (New-TaskSpec -Name "NoStall_CivilizationDashboard" -ScriptRelPath "no_stall\research\run_civilization_dashboard_pipeline.ps1" -Time "16:10"),
    (New-TaskSpec -Name "NoStall_CivilizationTriOverlayerIntegration" -ScriptRelPath "no_stall\research\run_civilization_tri_overlayer_integration_pipeline.ps1" -Time "16:10"),
    (New-TaskSpec -Name "NoStall_SchedulerOS" -ScriptRelPath "no_stall\research\run_scheduler_pipeline.ps1" -Time "16:50")
)

if ($Rebuild) {
    $Cleanup = $true
}
$doCleanup = $Cleanup.IsPresent -or $CleanupOnly.IsPresent
$doRegister = (-not $NoRegister.IsPresent) -and (-not $CleanupOnly.IsPresent)
if ($Rebuild) {
    $doRegister = $true
}

Write-Host "=== NoStall Task Manager (67-line) ==="
Write-Host "RepoRoot: $RepoRoot"
if ($DryRun) {
    Write-Host "Mode: DRYRUN"
}
if ($CleanupOnly) {
    Write-Host "Mode: CLEANUP-ONLY"
} elseif ($Rebuild) {
    Write-Host "Mode: REBUILD (cleanup + register)"
} elseif ($Cleanup -and $NoRegister) {
    Write-Host "Mode: CLEANUP (NoRegister)"
}

if ($doCleanup) {
    Write-Host ""
    Write-Host "=== Cleanup NoStall tasks ==="
    foreach ($t in $tasks) {
        Unregister-NostallTask -Spec $t -Dry $DryRun.IsPresent
    }
}

if ($doRegister) {
    Write-Host ""
    Write-Host "=== Register NoStall tasks ==="
    foreach ($t in $tasks) {
        Register-NostallTask -Spec $t -Root $RepoRoot -Dry $DryRun.IsPresent
    }
} elseif (-not $doCleanup) {
    Write-Host "[INFO] Nothing to do. Use -Cleanup / -CleanupOnly / -Rebuild or default register mode."
}

Write-Host ""
Write-Host "=== Done ==="
Write-Host "Query examples:"
Write-Host '  schtasks /query /tn "NoStall_StructureAutotune" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_ReasonerDailyReport" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_RuleCandidateReport" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_RuleEvolution" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_MapViewer" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_KernelRevision" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_StructureAutotuneApply" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_LineageFactorTuning" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_HyperLaw" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_SelfStabilizer" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_DailyReport" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightSynthesizer" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightFeedback" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightLawStrength" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightLawDrift" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_ConceptStarMap" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightPriority" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightInjection" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightFlow" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_InsightSteering" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_SchedulerOS" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationIndex" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationStabilizer" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationLattice" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationForecast" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationNavigation" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationActuator" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationAutoDrive" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationJudge" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMetaSupervisor" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMetaPolicy" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationPolicyOrchestrator" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationAlignmentKernel" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMetaCausality" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationCausalDecision" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMultiAgent" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationAutoExecutor" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationAutoFeedback" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationAdaptiveLoop" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationStructuralIntelligence" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationStructuralEvolution" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationStructuralCoherence" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationStructuralField" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationBehavioralDynamics" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationBehaviorEvolutionFeedback" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMiniAdapter" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMultiFeedback" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_ParallelCivilizations" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationDiversityCoherence" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationExternalConstraints" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationInternalAdaptation" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMiniDarwinAdaptiveEvolution" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationMultiEnvironment" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationEnvironmentBranching" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationEnvironmentEvolution" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationEnvironmentSpeciation" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationCladeAdaptation" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationCladeSpecialization" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationCladeInteraction" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationCladeInteractionEvolution" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationCoEvolution" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationCoEvolutionField" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationFieldConsolidation" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationDashboard" /v /fo list'
Write-Host '  schtasks /query /tn "NoStall_CivilizationTriOverlayerIntegration" /v /fo list'
