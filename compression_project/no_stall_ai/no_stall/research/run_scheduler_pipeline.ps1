# ===============================================
# Scheduler OS v1 Pipeline
# Steps:
#   1) build scheduler_status.json
#   2) run self-heal (1 retry/task/day)
#   3) build scheduler_plan.json (proposal only)
#   4) apply scheduler_plan with v1.5 guard
#   5) mini decision trace health check
#   6) evaluate evolution control (v2.0)
#   7) apply mini->scheduler feedback (v1.9 guarded)
#   8) append scheduler_history.jsonl (7-day)
#   9) run parallel decision v05 -> v06 -> v06.1
#  10) run reasoning convergence trace update (parallel civilization v2.0)
#  11) build convergence anomaly (v0.3)
#  12) build convergence drift forecast (v0.4)
#  13) build convergence self-heal decision (v0.6)
#  14) execute self-heal action if triggered (optional)
#  15) evaluate self-heal outcome (v0.6.2)
#  16) append self-heal outcome history (v0.6.3)
#  17) build self-heal policy (v0.6.3)
#  18) build parallel outputs (v0.1)
#  19) export net-mini knowledge (v0.1)
#  20) absorb net-mini knowledge to dictionary mini (v0.1)
#  21) build civilization insight (v2.1)
#  22) build civilization insight trend (v2.1.2)
#  23) run multi-civilization compare (v2.2)
#  24) build civilization gene signature (v2.3)
#  25) build observation alerts (Gen1 v1.0)
#  26) auto threshold tuning (Gen2 v2.01)
#  26.5) sync latest snapshot to GitHub (optional)
#  27) run parallel mini reinforcement cycle (v0.2)
#  28) append parallel mini cycle history (v0.2)
#  29) build scheduler_dashboard.html
#  30) build parallel mini reinforcement dashboard
#  31) run civilization loop (Day1->Day8 integrated)
#  32) build civilization policy dashboard (Day2.5 v0.1)
#  33) build civilization correction dashboard (Day3.5 v0.1)
#  34) build civilization evolution dashboard (Day4.5 v0.1)
#  35) build civilization meta-policy dashboard (Day5.5 v0.1)
#  36) build civilization structural evolution dashboard (Day6.5 v0.1)
#  37) build civilization knowledge evolution dashboard (Day7.5 v0.1)
#  38) refresh research center
# ===============================================

param(
    [string]$StatusJson = "no_stall/scheduler/scheduler_status.json",
    [string]$HealJson = "no_stall/scheduler/scheduler_heal_result.json",
    [string]$PlanJson = "no_stall/scheduler/scheduler_plan.json",
    [string]$ApplyJson = "no_stall/scheduler/scheduler_apply_result.json",
    [string]$HistoryJsonl = "no_stall/scheduler/scheduler_history.jsonl",
    [string]$MiniTraceJsonl = "no_stall/scheduler/mini_decision_trace.jsonl",
    [string]$MiniTraceHealthJson = "no_stall/scheduler/mini_trace_health.json",
    [string]$MiniFeedbackJson = "no_stall/scheduler/mini_feedback_report.json",
    [string]$EvolutionDecisionJson = "no_stall/scheduler/evolution_control_decision.json",
    [string]$EvolutionConfigJson = "no_stall/scheduler/evolution_config.json",
    [string]$EvolutionProfile = "balanced",
    [string]$EvolutionProfileDir = "no_stall/scheduler/evolution_profiles",
    [string]$WeightsStateJson = "no_stall/scheduler/scheduler_weights.json",
    [string]$ParallelDecisionOutputDir = "no_stall/parallel_decision/output",
    [string]$ParallelDecisionSnapshotDir = "no_stall/snapshots_v01",
    [string]$ParallelDecisionSnapshotStoreDir = "no_stall/snapshots",
    [string]$ConvergenceTraceJson = "no_stall/reasoning/output/convergence_trace_v01.json",
    [string]$ConvergenceTraceHistoryJsonl = "no_stall/reasoning/output/convergence_trace_history_v01.jsonl",
    [string]$ConvergenceParallelCompareJson = "no_stall/reasoning/output/convergence_parallel_compare_v20.json",
    [string]$ConvergenceParallelBranchStateJson = "no_stall/reasoning/output/convergence_parallel_civilization_state_v20.json",
    [string]$ConvergenceAnomalyJson = "no_stall/reasoning/output/convergence_anomaly_v03.json",
    [string]$ConvergenceDriftForecastJson = "no_stall/reasoning/output/convergence_drift_forecast_v04.json",
    [string]$ConvergenceDriftHistoryJsonl = "no_stall/reasoning/output/convergence_drift_history_v04.jsonl",
    [string]$ConvergenceSelfHealJson = "no_stall/reasoning/output/convergence_self_heal_v06.json",
    [string]$ConvergenceSelfHealAppliedJson = "no_stall/reasoning/output/convergence_self_heal_applied_v061.json",
    [string]$ConvergenceBeforeAnomalyJson = "no_stall/reasoning/output/convergence_anomaly_before_v061.json",
    [string]$ConvergenceBeforeDriftForecastJson = "no_stall/reasoning/output/convergence_drift_forecast_before_v061.json",
    [string]$ConvergenceSelfHealOutcomeJson = "no_stall/reasoning/output/convergence_self_heal_outcome_v062.json",
    [string]$ConvergenceSelfHealHistoryJsonl = "no_stall/reasoning/output/heal_outcome_history_v063.jsonl",
    [string]$ConvergenceSelfHealPolicyJson = "no_stall/reasoning/output/convergence_self_heal_policy_v063.json",
    [string]$NetMiniRawParallelJsonl = "no_stall/research/net_mini_outputs/raw_parallel_results.jsonl",
    [string]$NetMiniParallelOutputsJson = "no_stall/research/net_mini_outputs/parallel_outputs.json",
    [string]$NetMiniParallelOutputsLogJson = "no_stall/research/net_mini_outputs/parallel_outputs_log.json",
    [string]$NetMiniParallelOutputsHistoryJsonl = "no_stall/research/net_mini_outputs/parallel_outputs_history_v05.jsonl",
    [string]$NetMiniParallelIntegrationTreeJson = "no_stall/research/net_mini_outputs/parallel_integration_tree_v051.json",
    [string]$NetMiniParallelConfigJson = "no_stall/net_mini/config/parallel_thresholds_v031.json",
    [string]$NetMiniKnowledgeJson = "no_stall/research/net_mini_outputs/net_mini_knowledge_v01.json",
    [string]$NetMiniKnowledgeExportLogJson = "no_stall/research/net_mini_outputs/export_log_v01.json",
    [string]$DictionaryDir = "no_stall/dictionary",
    [string]$DictionaryAbsorbResultJson = "no_stall/dictionary/dictionary_absorb_result_v01.json",
    [string]$ConvergenceParallelCivilizationInsightJson = "no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json",
    [string]$ConvergenceParallelCivilizationInsightTrendJson = "no_stall/reasoning/output/convergence_parallel_civilization_insight_trend_v211.json",
    [string]$ConvergenceParallelCivilizationInsightHistoryJsonl = "no_stall/reasoning/output/convergence_parallel_civilization_insight_history_v211.jsonl",
    [string]$ConvergenceParallelMultiCompareJson = "no_stall/reasoning/output/convergence_parallel_multi_compare_v22.json",
    [string]$ConvergenceParallelCivilizationGeneJson = "no_stall/reasoning/output/convergence_parallel_civilization_gene_v23.json",
    [string]$GeneThresholdJson = "no_stall/reasoning/config/gene_thresholds_v231.json",
    [string]$SchedulerAlertsJson = "no_stall/scheduler/scheduler_alerts.json",
    [string]$SchedulerAlertsHistoryJsonl = "no_stall/scheduler/scheduler_alerts.jsonl",
    [string]$HistoryValidatorReportJson = "no_stall/scheduler/history_validator_report.json",
    [string]$AlertPrecisionSummaryJson = "no_stall/scheduler/alert_precision_summary.json",
    [string]$AutoThresholdsJson = "no_stall/scheduler/auto_thresholds_v201.json",
    [string]$AutoThresholdReportJson = "no_stall/scheduler/auto_threshold_tuning_report_v201.json",
    [string]$ParallelCycleViews = "abstract,implementation,counterexample,drift_probe,constraint_hard,multiview_logic",
    [string]$ParallelCycleProblemGeneratorConfigJson = "no_stall/minis/config/problem_generator_config_v01.json",
    [string]$ParallelCycleSolverConfigJson = "no_stall/minis/config/solver_config_v01.json",
    [string]$ParallelCycleFuseConfigJson = "no_stall/minis/config/fuse_config_v02.json",
    [string]$ParallelCycleReportJson = "no_stall/minis/parallel_cycle_report_v02.json",
    [string]$ParallelCycleHistoryJsonl = "no_stall/minis/parallel_cycle_history_v02.jsonl",
    [string]$ParallelCycleHistoryAppendJson = "no_stall/minis/parallel_cycle_history_append_result_v02.json",
    [string]$ParallelMiniReinforcementDashboardHtml = "no_stall/dashboard/parallel_mini_reinforcement_dashboard_v02.html",
    [string]$ParallelMiniReinforcementDashboardJson = "no_stall/dashboard/parallel_mini_reinforcement_dashboard_v02.json",
    [string]$CivilizationLoopStateJson = "no_stall/loop/loop_state_v01.json",
    [string]$CivilizationLoopHistoryJsonl = "no_stall/loop/loop_history_v01.jsonl",
    [string]$CivilizationLoopResultJson = "no_stall/loop/loop_result_v01.json",
    [string]$CivilizationPolicyDashboardHtml = "no_stall/dashboard/civilization_policy_dashboard_v01.html",
    [string]$CivilizationPolicyDashboardJson = "no_stall/dashboard/civilization_policy_dashboard_v01.json",
    [string]$CivilizationCorrectionDashboardHtml = "no_stall/dashboard/civilization_correction_dashboard_v01.html",
    [string]$CivilizationCorrectionDashboardJson = "no_stall/dashboard/civilization_correction_dashboard_v01.json",
    [string]$CivilizationEvolutionDashboardHtml = "no_stall/dashboard/civilization_evolution_dashboard_v01.html",
    [string]$CivilizationEvolutionDashboardJson = "no_stall/dashboard/civilization_evolution_dashboard_v01.json",
    [string]$CivilizationMetaPolicyDashboardHtml = "no_stall/dashboard/civilization_meta_policy_dashboard_v01.html",
    [string]$CivilizationMetaPolicyDashboardJson = "no_stall/dashboard/civilization_meta_policy_dashboard_v01.json",
    [string]$CivilizationStructuralEvolutionDashboardHtml = "no_stall/research/civilization_structural_evolution_dashboard.html",
    [string]$CivilizationStructuralEvolutionDashboardJson = "no_stall/research/civilization_structural_evolution_dashboard.json",
    [string]$CivilizationKnowledgeEvolutionDashboardHtml = "no_stall/dashboard/civilization_knowledge_evolution_dashboard_v01.html",
    [string]$CivilizationKnowledgeEvolutionDashboardJson = "no_stall/dashboard/civilization_knowledge_evolution_dashboard_v01.json",
    [string]$ParallelDecisionParentState = "nostall_main",
    [string]$GitHubSyncResultJson = "no_stall/parallel_decision/output/github_sync_result_v01.json",
    [string]$GitHubSyncHistoryJsonl = "no_stall/github/state/github_sync_history.jsonl",
    [switch]$EnableGitHubSync,
    [string]$DashboardHtml = "no_stall/scheduler/scheduler_dashboard.html",
    [string]$ZeroApiDailyPath = "no_stall/map_kernel/zero_api_daily_stats.json",
    [string]$LongitudinalJson = "no_stall/map_kernel/kernel_longitudinal_stats.json",
    [string]$ResearchCenterHtml = "no_stall/dashboard/research_center.html",
    [string]$ResearchCenterMeta = "no_stall/dashboard/research_center_meta.json"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Invoke-Step {
    param([string]$Title, [scriptblock]$Body)
    Write-Host "=== $Title ==="
    & $Body
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] $Title failed (exit=$LASTEXITCODE)" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step "SchedulerOS 1/27 Build status" {
    python -m no_stall_ai.no_stall.scheduler.build_scheduler_status `
      --output-json $StatusJson
}

Invoke-Step "SchedulerOS 2/27 Self-heal" {
    python -m no_stall_ai.no_stall.scheduler.scheduler_self_heal `
      --status-json $StatusJson `
      --output-json $HealJson
}

Invoke-Step "SchedulerOS 2.1/38 Parallel Mini Reinforcement Cycle (v0.2 pre-loop)" {
    python -m no_stall_ai.no_stall.minis.parallel_cycle_orchestrator_v02 `
      --views $ParallelCycleViews `
      --problem-generator-config $ParallelCycleProblemGeneratorConfigJson `
      --solver-config $ParallelCycleSolverConfigJson `
      --fuse-config $ParallelCycleFuseConfigJson `
      --output-report-path $ParallelCycleReportJson
}

Invoke-Step "SchedulerOS 2.2/38 Append parallel mini cycle history (v0.2 pre-loop)" {
    python -m no_stall_ai.no_stall.minis.build_parallel_cycle_history_v02 `
      --report-json $ParallelCycleReportJson `
      --history-jsonl $ParallelCycleHistoryJsonl `
      --output-json $ParallelCycleHistoryAppendJson
}

Invoke-Step "SchedulerOS 2.3/38 Build parallel mini reinforcement dashboard (pre-loop)" {
    python -m no_stall_ai.no_stall.dashboard.build_parallel_mini_reinforcement_dashboard_v02 `
      --history-jsonl $ParallelCycleHistoryJsonl `
      --output-html $ParallelMiniReinforcementDashboardHtml `
      --output-json $ParallelMiniReinforcementDashboardJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 2.4/38 Civilization Loop (Day1->Day8 integrated pre-plan)" {
    python -m no_stall_ai.no_stall.loop.run_civilization_loop_v01 `
      --state-json $CivilizationLoopStateJson `
      --history-jsonl $CivilizationLoopHistoryJsonl `
      --explore-json $ParallelCycleReportJson `
      --reinforce-json $ParallelMiniReinforcementDashboardJson `
      --output-json $CivilizationLoopResultJson
}

Invoke-Step "SchedulerOS 3/27 Build proposal plan" {
    python -m no_stall_ai.no_stall.scheduler.build_scheduler_plan `
      --status-json $StatusJson `
      --heal-json $HealJson `
      --zero-api-json $ZeroApiDailyPath `
      --longitudinal-json $LongitudinalJson `
      --civilization-loop-result-json $CivilizationLoopResultJson `
      --output-json $PlanJson
}

Invoke-Step "SchedulerOS 4/27 Guarded auto-apply" {
    python -m no_stall_ai.no_stall.scheduler.scheduler_apply_plan `
      --plan-json $PlanJson `
      --status-json $StatusJson `
      --heal-json $HealJson `
      --zero-api-json $ZeroApiDailyPath `
      --output-json $ApplyJson
}

Invoke-Step "SchedulerOS 5/27 Mini trace health check" {
    python -m no_stall_ai.no_stall.scheduler.check_mini_trace_health `
      --mini-trace-jsonl $MiniTraceJsonl `
      --output-json $MiniTraceHealthJson `
      --min-recent-rows 1 `
      --recent-window 20
}

Invoke-Step "SchedulerOS 6/27 Evaluate evolution control (v2.0)" {
    python -m no_stall_ai.no_stall.scheduler.scheduler_evolution_controller `
      --history-jsonl $HistoryJsonl `
      --mini-trace-health-json $MiniTraceHealthJson `
      --mini-feedback-json $MiniFeedbackJson `
      --weights-state-json $WeightsStateJson `
      --config-json $EvolutionConfigJson `
      --profile $EvolutionProfile `
      --profile-dir $EvolutionProfileDir `
      --output-json $EvolutionDecisionJson
}

Invoke-Step "SchedulerOS 7/27 Apply mini feedback (v1.9 guarded)" {
    $beta = 0.03
    if (Test-Path $EvolutionDecisionJson) {
        try {
            $e = Get-Content $EvolutionDecisionJson -Raw | ConvertFrom-Json
            if ($null -ne $e.targets -and $null -ne $e.targets.beta) {
                $beta = [double]$e.targets.beta
            }
        } catch {
            $beta = 0.03
        }
    }
    python -m no_stall_ai.no_stall.scheduler.scheduler_apply_mini_feedback `
      --mini-trace-jsonl $MiniTraceJsonl `
      --mini-trace-health-json $MiniTraceHealthJson `
      --status-json $StatusJson `
      --history-jsonl $HistoryJsonl `
      --weights-state-json $WeightsStateJson `
      --output-json $MiniFeedbackJson `
      --beta $beta
}

Invoke-Step "SchedulerOS 8/27 Build history" {
    python -m no_stall_ai.no_stall.scheduler.build_scheduler_history `
      --status-json $StatusJson `
      --heal-json $HealJson `
      --plan-json $PlanJson `
      --apply-json $ApplyJson `
      --mini-feedback-json $MiniFeedbackJson `
      --mini-trace-health-json $MiniTraceHealthJson `
      --evolution-control-json $EvolutionDecisionJson `
      --civilization-loop-result-json $CivilizationLoopResultJson `
      --history-jsonl $HistoryJsonl `
      --keep-days 14
}

Invoke-Step "SchedulerOS 9/27 Parallel decision v05->v06->v06.1" {
    python -m no_stall_ai.no_stall.parallel_decision.run_parallel_decision_pipeline_v061 `
      --output-dir $ParallelDecisionOutputDir `
      --snapshot-base-dir $ParallelDecisionSnapshotDir `
      --snapshot-store-dir $ParallelDecisionSnapshotStoreDir `
      --parent-state $ParallelDecisionParentState
}

Invoke-Step "SchedulerOS 10/27 Reasoning convergence trace (parallel civilization v2.0)" {
    python -m no_stall_ai.no_stall.reasoning.run_parallel_convergence_v20 `
      --plan-json $PlanJson `
      --output-json $ConvergenceTraceJson `
      --history-jsonl $ConvergenceTraceHistoryJsonl `
      --compare-json $ConvergenceParallelCompareJson `
      --self-heal-policy-json $ConvergenceSelfHealPolicyJson `
      --drift-forecast-json $ConvergenceDriftForecastJson `
      --civilization-state-json $ConvergenceParallelBranchStateJson `
      --civilization-insight-json $ConvergenceParallelCivilizationInsightJson `
      --civilization-insight-trend-json $ConvergenceParallelCivilizationInsightTrendJson `
      --branches 10 `
      --survivors 4
}

Invoke-Step "SchedulerOS 11/27 Build convergence anomaly (v0.3)" {
    python -m no_stall_ai.no_stall.reasoning.build_convergence_anomaly_v03 `
      --history-jsonl $ConvergenceTraceHistoryJsonl `
      --output-json $ConvergenceAnomalyJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 12/27 Build convergence drift forecast (v0.4)" {
    python -m no_stall_ai.no_stall.reasoning.build_convergence_drift_forecast_v04 `
      --history-jsonl $ConvergenceTraceHistoryJsonl `
      --anomaly-json $ConvergenceAnomalyJson `
      --output-json $ConvergenceDriftForecastJson `
      --output-history-jsonl $ConvergenceDriftHistoryJsonl `
      --window-days 7
}

Invoke-Step "SchedulerOS 13/27 Build convergence self-heal (v0.6)" {
    python -m no_stall_ai.no_stall.reasoning.build_convergence_self_heal_v06 `
      --drift-forecast-json $ConvergenceDriftForecastJson `
      --drift-history-jsonl $ConvergenceDriftHistoryJsonl `
      --anomaly-json $ConvergenceAnomalyJson `
      --policy-json $ConvergenceSelfHealPolicyJson `
      --civilization-insight-json $ConvergenceParallelCivilizationInsightJson `
      --output-json $ConvergenceSelfHealJson `
      --window-days 7
}

$SelfHealTriggered = $false
$SelfHealAction = "none"
$SelfHealSeverity = "none"
$SelfHealReasons = @()
$SelfHealBoost = 0
$SelfHealReset = $false
if (Test-Path $ConvergenceSelfHealJson) {
    try {
        $sh = Get-Content $ConvergenceSelfHealJson -Raw | ConvertFrom-Json
        if ($null -ne $sh.action) { $SelfHealAction = [string]$sh.action }
        if ($null -ne $sh.severity) { $SelfHealSeverity = [string]$sh.severity }
        if ($null -ne $sh.reasons) { $SelfHealReasons = @($sh.reasons) }
        if ($null -ne $sh.actions -and $null -ne $sh.actions.rerun_converge_v01) {
            $SelfHealTriggered = [bool]$sh.actions.rerun_converge_v01
        }
        if ($null -ne $sh.actions -and $null -ne $sh.actions.heal_depth_boost) {
            $SelfHealBoost = [int]$sh.actions.heal_depth_boost
        }
        if ($null -ne $sh.actions -and $null -ne $sh.actions.reset_filter_weights) {
            $SelfHealReset = [bool]$sh.actions.reset_filter_weights
        }
    } catch {
        $SelfHealTriggered = $false
        $SelfHealAction = "none"
        $SelfHealSeverity = "none"
        $SelfHealReasons = @()
        $SelfHealBoost = 0
        $SelfHealReset = $false
    }
}

# v0.6.2 before snapshot for outcome comparison
if (Test-Path $ConvergenceAnomalyJson) {
    Copy-Item -Path $ConvergenceAnomalyJson -Destination $ConvergenceBeforeAnomalyJson -Force
}
if (Test-Path $ConvergenceDriftForecastJson) {
    Copy-Item -Path $ConvergenceDriftForecastJson -Destination $ConvergenceBeforeDriftForecastJson -Force
}

$AppliedMaxRetries = 1
$AppliedReset = $false
$AppliedRerun = $false

if ($SelfHealTriggered) {
    Invoke-Step "SchedulerOS 14/27 Execute self-heal action (reconverge once)" {
        if ($SelfHealBoost -gt 0) {
            $AppliedMaxRetries = 1 + $SelfHealBoost
            python -m no_stall_ai.no_stall.scheduler.scheduler_self_heal `
              --status-json $StatusJson `
              --output-json $HealJson `
              --max-retries-per-task $AppliedMaxRetries
        }

        if ($SelfHealReset) {
            @'
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from no_stall_ai.no_stall.scheduler.build_scheduler_plan import DEFAULT_WEIGHTS, TUNING_ALPHA

path = Path(r"__WEIGHTS_STATE_PATH__")
payload = {
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "weights": {k: float(v) for k, v in DEFAULT_WEIGHTS.items()},
    "alpha": float(TUNING_ALPHA),
    "last_update": datetime.now(timezone.utc).date().isoformat(),
    "note": "self_heal_v061_reset",
}
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
'@.Replace("__WEIGHTS_STATE_PATH__", $WeightsStateJson) | python -
            $AppliedReset = $true
        }

        python -m no_stall_ai.no_stall.reasoning.run_convergence_trace_v01 `
          --plan-json $PlanJson `
          --output-json $ConvergenceTraceJson `
          --history-jsonl $ConvergenceTraceHistoryJsonl

        python -m no_stall_ai.no_stall.reasoning.build_convergence_anomaly_v03 `
          --history-jsonl $ConvergenceTraceHistoryJsonl `
          --output-json $ConvergenceAnomalyJson `
          --window-days 7

        python -m no_stall_ai.no_stall.reasoning.build_convergence_drift_forecast_v04 `
          --history-jsonl $ConvergenceTraceHistoryJsonl `
          --anomaly-json $ConvergenceAnomalyJson `
          --output-json $ConvergenceDriftForecastJson `
          --output-history-jsonl $ConvergenceDriftHistoryJsonl `
          --window-days 7

        $AppliedRerun = $true
    }
}

$ConvergenceSelfHealAppliedPayload = @{
    timestamp = (Get-Date).ToUniversalTime().ToString("o")
    version = "v0.6.1"
    triggered = $SelfHealTriggered
    action = $SelfHealAction
    severity = $SelfHealSeverity
    reasons = @($SelfHealReasons)
    applied = @{
        rerun_converge_v01 = $AppliedRerun
        reset_filter_weights = $AppliedReset
        heal_depth_boost = [int]$SelfHealBoost
        max_retries_per_task = [int]$AppliedMaxRetries
    }
}
$ConvergenceSelfHealAppliedPayload | ConvertTo-Json -Depth 8 | Set-Content -Path $ConvergenceSelfHealAppliedJson -Encoding UTF8

Invoke-Step "SchedulerOS 15/27 Evaluate self-heal outcome (v0.6.2)" {
    python -m no_stall_ai.no_stall.reasoning.build_convergence_self_heal_outcome_v062 `
      --before-forecast-json $ConvergenceBeforeDriftForecastJson `
      --before-anomaly-json $ConvergenceBeforeAnomalyJson `
      --after-forecast-json $ConvergenceDriftForecastJson `
      --after-anomaly-json $ConvergenceAnomalyJson `
      --applied-json $ConvergenceSelfHealAppliedJson `
      --output-json $ConvergenceSelfHealOutcomeJson
}

Invoke-Step "SchedulerOS 16/27 Append self-heal outcome history (v0.6.3)" {
    python -m no_stall_ai.no_stall.reasoning.build_convergence_self_heal_history_v063 `
      --outcome-json $ConvergenceSelfHealOutcomeJson `
      --self-heal-json $ConvergenceSelfHealJson `
      --applied-json $ConvergenceSelfHealAppliedJson `
      --before-forecast-json $ConvergenceBeforeDriftForecastJson `
      --before-anomaly-json $ConvergenceBeforeAnomalyJson `
      --after-forecast-json $ConvergenceDriftForecastJson `
      --after-anomaly-json $ConvergenceAnomalyJson `
      --output-history-jsonl $ConvergenceSelfHealHistoryJsonl
}

Invoke-Step "SchedulerOS 17/27 Build self-heal policy (v0.6.3)" {
    python -m no_stall_ai.no_stall.reasoning.build_convergence_self_heal_policy_v063 `
      --history-jsonl $ConvergenceSelfHealHistoryJsonl `
      --civilization-insight-json $ConvergenceParallelCivilizationInsightJson `
      --civilization-insight-trend-json $ConvergenceParallelCivilizationInsightTrendJson `
      --output-json $ConvergenceSelfHealPolicyJson `
      --window-rows 120
}

Invoke-Step "SchedulerOS 18/27 Build parallel outputs (v0.1)" {
    python -m no_stall_ai.no_stall.net_mini.build_parallel_outputs_v01 `
      --input $NetMiniRawParallelJsonl `
      --output $NetMiniParallelOutputsJson `
      --log $NetMiniParallelOutputsLogJson `
      --history-jsonl $NetMiniParallelOutputsHistoryJsonl `
      --integration-tree-json $NetMiniParallelIntegrationTreeJson `
      --config-json $NetMiniParallelConfigJson
}

Invoke-Step "SchedulerOS 19/27 Export net-mini knowledge (v0.1)" {
    python -m no_stall_ai.no_stall.net_mini.export_knowledge_v01 `
      --input $NetMiniParallelOutputsJson `
      --output $NetMiniKnowledgeJson `
      --log $NetMiniKnowledgeExportLogJson
}

Invoke-Step "SchedulerOS 20/27 Absorb net-mini knowledge to dictionary mini (v0.1)" {
    python -m no_stall_ai.no_stall.dictionary.run_dictionary_absorb_v01 `
      --input-json $NetMiniKnowledgeJson `
      --dictionary-dir $DictionaryDir `
      --output-json $DictionaryAbsorbResultJson
}

Invoke-Step "SchedulerOS 21/27 Build civilization insight (v2.1)" {
    python -m no_stall_ai.no_stall.reasoning.build_parallel_civilization_insight_v21 `
      --civilization-state-json $ConvergenceParallelBranchStateJson `
      --compare-json $ConvergenceParallelCompareJson `
      --output-json $ConvergenceParallelCivilizationInsightJson
}

Invoke-Step "SchedulerOS 22/27 Build civilization insight trend (v2.1.2)" {
    python -m no_stall_ai.no_stall.reasoning.build_civilization_insight_trend_v211 `
      --insight-json $ConvergenceParallelCivilizationInsightJson `
      --history-jsonl $ConvergenceParallelCivilizationInsightHistoryJsonl `
      --output-json $ConvergenceParallelCivilizationInsightTrendJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 23/27 Run multi-civilization compare (v2.2)" {
    python -m no_stall_ai.no_stall.reasoning.run_parallel_civilizations_v22 `
      --plan-json $PlanJson `
      --self-heal-policy-json $ConvergenceSelfHealPolicyJson `
      --drift-forecast-json $ConvergenceDriftForecastJson `
      --civilization-insight-json $ConvergenceParallelCivilizationInsightJson `
      --civilization-insight-trend-json $ConvergenceParallelCivilizationInsightTrendJson `
      --output-json $ConvergenceParallelMultiCompareJson `
      --branches 10
}

Invoke-Step "SchedulerOS 24/27 Build civilization gene signature (v2.3)" {
    python -m no_stall_ai.no_stall.reasoning.build_parallel_civilization_gene_v23 `
      --multi-compare-json $ConvergenceParallelMultiCompareJson `
      --output-json $ConvergenceParallelCivilizationGeneJson `
      --top-n 4
}

Invoke-Step "SchedulerOS 25/28 Build observation alerts (Gen1 v1.0)" {
    python -m no_stall_ai.no_stall.scheduler.build_observation_alerts_v101 `
      --scheduler-history-jsonl $HistoryJsonl `
      --parallel-outputs-history-jsonl $NetMiniParallelOutputsHistoryJsonl `
      --output-alerts-json $SchedulerAlertsJson `
      --output-alerts-history-jsonl $SchedulerAlertsHistoryJsonl `
      --output-validator-report-json $HistoryValidatorReportJson `
      --output-precision-summary-json $AlertPrecisionSummaryJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 26/28 Auto threshold tuning (Gen2 v2.01)" {
    python -m no_stall_ai.no_stall.scheduler.build_auto_threshold_tuner_v201 `
      --scheduler-alerts-json $SchedulerAlertsJson `
      --scheduler-alerts-history-jsonl $SchedulerAlertsHistoryJsonl `
      --parallel-outputs-history-jsonl $NetMiniParallelOutputsHistoryJsonl `
      --output-thresholds-json $AutoThresholdsJson `
      --output-report-json $AutoThresholdReportJson
}

if ($EnableGitHubSync.IsPresent) {
    Invoke-Step "SchedulerOS 26.5/28 Sync latest snapshot to GitHub" {
        python -m no_stall_ai.no_stall.driver.github_sync_v01 push-latest `
          --snapshot-store-dir $ParallelDecisionSnapshotStoreDir `
          --history-jsonl-path $GitHubSyncHistoryJsonl `
          --result-json $GitHubSyncResultJson `
          --silent
    }
}

Invoke-Step "SchedulerOS 29/31 Build dashboard" {
    python -m no_stall_ai.no_stall.scheduler.build_scheduler_dashboard `
      --status-json $StatusJson `
      --heal-json $HealJson `
      --plan-json $PlanJson `
      --apply-json $ApplyJson `
      --history-jsonl $HistoryJsonl `
      --mini-trace-jsonl $MiniTraceJsonl `
      --mini-trace-health-json $MiniTraceHealthJson `
      --mini-feedback-json $MiniFeedbackJson `
      --evolution-control-json $EvolutionDecisionJson `
      --parallel-decision-v05-json "$ParallelDecisionOutputDir/decision_plan_v05.json" `
      --parallel-decision-equilibrium-v06-json "$ParallelDecisionOutputDir/decision_equilibrium_v06.json" `
      --parallel-decision-history-jsonl "$ParallelDecisionOutputDir/parallel_decision_history_v01.jsonl" `
      --convergence-trace-json $ConvergenceTraceJson `
      --convergence-trace-history-jsonl $ConvergenceTraceHistoryJsonl `
      --convergence-anomaly-json $ConvergenceAnomalyJson `
      --convergence-drift-forecast-json $ConvergenceDriftForecastJson `
      --convergence-drift-history-jsonl $ConvergenceDriftHistoryJsonl `
      --convergence-self-heal-json $ConvergenceSelfHealJson `
      --convergence-self-heal-applied-json $ConvergenceSelfHealAppliedJson `
      --convergence-self-heal-outcome-json $ConvergenceSelfHealOutcomeJson `
      --convergence-self-heal-policy-json $ConvergenceSelfHealPolicyJson `
      --convergence-parallel-civilization-insight-json $ConvergenceParallelCivilizationInsightJson `
      --convergence-parallel-civilization-insight-trend-json $ConvergenceParallelCivilizationInsightTrendJson `
      --convergence-parallel-multi-compare-json $ConvergenceParallelMultiCompareJson `
      --convergence-parallel-civilization-gene-json $ConvergenceParallelCivilizationGeneJson `
      --parallel-outputs-history-jsonl $NetMiniParallelOutputsHistoryJsonl `
      --scheduler-alerts-json $SchedulerAlertsJson `
      --scheduler-alerts-history-jsonl $SchedulerAlertsHistoryJsonl `
      --history-validator-report-json $HistoryValidatorReportJson `
      --alert-precision-summary-json $AlertPrecisionSummaryJson `
      --auto-thresholds-json $AutoThresholdsJson `
      --auto-threshold-report-json $AutoThresholdReportJson `
      --window-days 7 `
      --gene-threshold-json $GeneThresholdJson `
      --github-sync-result-json $GitHubSyncResultJson `
      --github-sync-history-jsonl $GitHubSyncHistoryJsonl `
      --snapshot-store-dir $ParallelDecisionSnapshotStoreDir `
      --output-html $DashboardHtml
}

Invoke-Step "SchedulerOS 32/38 Build civilization policy dashboard (Day2.5 v0.1)" {
    python -m no_stall_ai.no_stall.dashboard.build_civilization_policy_dashboard_v01 `
      --history-jsonl $CivilizationLoopHistoryJsonl `
      --output-html $CivilizationPolicyDashboardHtml `
      --output-json $CivilizationPolicyDashboardJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 33/38 Build civilization correction dashboard (Day3.5 v0.1)" {
    python -m no_stall_ai.no_stall.dashboard.build_civilization_correction_dashboard_v01 `
      --history-jsonl $CivilizationLoopHistoryJsonl `
      --output-html $CivilizationCorrectionDashboardHtml `
      --output-json $CivilizationCorrectionDashboardJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 34/38 Build civilization evolution dashboard (Day4.5 v0.1)" {
    python -m no_stall_ai.no_stall.dashboard.build_civilization_evolution_dashboard_v01 `
      --history-jsonl $CivilizationLoopHistoryJsonl `
      --output-html $CivilizationEvolutionDashboardHtml `
      --output-json $CivilizationEvolutionDashboardJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 35/38 Build civilization meta-policy dashboard (Day5.5 v0.1)" {
    python -m no_stall_ai.no_stall.dashboard.build_civilization_meta_policy_dashboard_v01 `
      --history-jsonl $CivilizationLoopHistoryJsonl `
      --output-html $CivilizationMetaPolicyDashboardHtml `
      --output-json $CivilizationMetaPolicyDashboardJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 36/38 Build civilization structural evolution dashboard (Day6.5 v0.1)" {
    python -m no_stall_ai.no_stall.dashboard.build_civilization_structural_evolution_dashboard_v01 `
      --history-jsonl $CivilizationLoopHistoryJsonl `
      --output-html $CivilizationStructuralEvolutionDashboardHtml `
      --output-json $CivilizationStructuralEvolutionDashboardJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 37/38 Build civilization knowledge evolution dashboard (Day7.5 v0.1)" {
    python -m no_stall_ai.no_stall.dashboard.build_civilization_knowledge_evolution_dashboard_v01 `
      --history-jsonl $CivilizationLoopHistoryJsonl `
      --output-html $CivilizationKnowledgeEvolutionDashboardHtml `
      --output-json $CivilizationKnowledgeEvolutionDashboardJson `
      --window-days 7
}

Invoke-Step "SchedulerOS 38/38 Refresh Research Center" {
    python -m no_stall_ai.no_stall.dashboard.build_research_center `
      --scheduler-dashboard $DashboardHtml `
      --parallel-mini-reinforcement-dashboard $ParallelMiniReinforcementDashboardHtml `
      --civilization-policy-dashboard $CivilizationPolicyDashboardHtml `
      --civilization-correction-dashboard $CivilizationCorrectionDashboardHtml `
      --civilization-evolution-dashboard $CivilizationEvolutionDashboardHtml `
      --civilization-meta-policy-dashboard $CivilizationMetaPolicyDashboardHtml `
      --civilization-structural-evolution-dashboard $CivilizationStructuralEvolutionDashboardHtml `
      --civilization-knowledge-evolution-dashboard $CivilizationKnowledgeEvolutionDashboardHtml `
      --output-html $ResearchCenterHtml `
      --output-meta $ResearchCenterMeta
}

Write-Host "=== Scheduler OS Pipeline Finished ==="
