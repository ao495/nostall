"""
gflownet_explorer.py
GFlowNet + Tree of Thoughts Explorer - 探索最適化

並列探索を実行し、高スコアルートを優先サンプリング
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum
import logging
import math
import random

logger = logging.getLogger("gflownet_explorer")


class BranchStatus(Enum):
    """ブランチステータス"""
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"


class ExplorationPolicy(Enum):
    """探索政策"""
    DIVERGENT = "divergent"  # 探索寄り（多様性重視）
    CONVERGENT = "convergent"  # 収束寄り（安定性重視）
    ADAPTIVE = "adaptive"  # 自己調整型（状況に応じて自動調整）


@dataclass
class TreeOfThoughtsBranch:
    """
    Tree of Thoughts の枝（NoStall OS統合版）
    
    並列実行される探索パス
    ZeroToken v2 / Pattern / Self-Correct の統計を含む
    """
    branch_id: str
    plan: Any  # Plan オブジェクト
    execution_history: List[Dict[str, Any]] = field(default_factory=list)
    score: float = 0.0
    status: BranchStatus = BranchStatus.RUNNING
    step_count: int = 0
    duration_ms: float = 0.0
    pattern_usage_count: int = 0
    self_correct_count: int = 0
    zero_token_savings: float = 0.0  # ZeroToken v2削減率
    mini_language_compression: float = 0.0  # Mini Language圧縮率


class GFlowNetExplorer:
    """
    GFlowNet + Tree of Thoughts 探索器（NoStall OS専用版）
    
    並列探索を実行し、高スコアルートを優先サンプリング
    ZeroToken v2 / HSA / Pattern Registry / Self-Correct と完全統合
    """
    
    def __init__(
        self,
        num_branches: int = 3,
        sampling_temperature: float = 1.0,
        zero_token_router: Optional[Any] = None,
        hsa_memory: Optional[Any] = None,
        pattern_registry: Optional[Any] = None,
        exploration_policy: ExplorationPolicy = ExplorationPolicy.ADAPTIVE,
    ):
        """
        Parameters
        ----------
        num_branches : int
            探索ブランチ数
        sampling_temperature : float
            サンプリング温度（高いほど多様性が増す）
        zero_token_router : Optional[Any]
            ZeroTokenRouter インスタンス（ZeroToken v2統合用）
        hsa_memory : Optional[Any]
            HSAMemory インスタンス（長期記憶統合用）
        pattern_registry : Optional[Any]
            PatternRegistry インスタンス（パターン報酬統合用）
        exploration_policy : ExplorationPolicy
            探索政策（DIVERGENT / CONVERGENT / ADAPTIVE）
        """
        self.num_branches = num_branches
        self.sampling_temperature = sampling_temperature
        self.exploration_policy = exploration_policy
        self.branches: List[TreeOfThoughtsBranch] = []
        
        # NoStall OS統合コンポーネント
        self.zero_token_router = zero_token_router
        self.hsa_memory = hsa_memory
        self.pattern_registry = pattern_registry
        
        # Mini Language の初期化（内部記号言語）
        self._mini_language = None
        try:
            from .mini_language import MiniLanguage
            self._mini_language = MiniLanguage(
                pattern_registry=pattern_registry,
                hsa_memory=hsa_memory,
            )
            logger.info("[GFlowNetExplorer] Mini Language initialized")
        except ImportError:
            logger.warning("[GFlowNetExplorer] Mini Language not available")
        
        # ZeroToken v2 エンコーダー（圧縮探索用）
        self._latent_encoder = None
        if zero_token_router:
            try:
                from .zero_token_v2 import LatentEncoder
                self._latent_encoder = LatentEncoder()
                logger.info("[GFlowNetExplorer] ZeroToken v2 encoder initialized")
            except ImportError:
                logger.warning("[GFlowNetExplorer] ZeroToken v2 encoder not available")
        
        # 探索政策に応じたパラメータを設定
        self._apply_policy_settings()
    
    def _apply_policy_settings(self) -> None:
        """探索政策に応じたパラメータを設定"""
        if self.exploration_policy == ExplorationPolicy.DIVERGENT:
            # 探索寄り: 多様性重視
            self.sampling_temperature = max(self.sampling_temperature, 1.5)
            self.num_branches = max(self.num_branches, 5)
            logger.info(f"[GFlowNetExplorer] Policy: DIVERGENT (temp={self.sampling_temperature}, branches={self.num_branches})")
        elif self.exploration_policy == ExplorationPolicy.CONVERGENT:
            # 収束寄り: 安定性重視
            self.sampling_temperature = min(self.sampling_temperature, 0.7)
            self.num_branches = min(self.num_branches, 3)
            logger.info(f"[GFlowNetExplorer] Policy: CONVERGENT (temp={self.sampling_temperature}, branches={self.num_branches})")
        elif self.exploration_policy == ExplorationPolicy.ADAPTIVE:
            # 自己調整型: 状況に応じて自動調整
            # HSA Memoryから成功率を取得して調整
            if self.hsa_memory:
                try:
                    # 全体的な成功率を取得（簡易版）
                    # 実際の実装では、タスクタイプ別の成功率を取得
                    self.sampling_temperature = 1.0  # デフォルト
                    logger.info(f"[GFlowNetExplorer] Policy: ADAPTIVE (will adjust based on HSA Memory)")
                except Exception:
                    self.sampling_temperature = 1.0
            else:
                self.sampling_temperature = 1.0
            logger.info(f"[GFlowNetExplorer] Policy: ADAPTIVE (temp={self.sampling_temperature}, branches={self.num_branches})")
    
    def set_exploration_policy(self, policy: ExplorationPolicy) -> None:
        """
        探索政策を設定
        
        Parameters
        ----------
        policy : ExplorationPolicy
            探索政策
        """
        self.exploration_policy = policy
        self._apply_policy_settings()
        logger.info(f"[GFlowNetExplorer] Exploration policy changed to: {policy.value}")
    
    def explore(
        self,
        task_type: str,
        target: str,
        metadata: Dict[str, Any],
        react_planner: Any,
        available_minis: List[str],
        patterns: Optional[List[Dict[str, Any]]] = None,
    ) -> List[TreeOfThoughtsBranch]:
        """
        並列探索を実行（NoStall OS統合版）
        
        ZeroToken v2 / HSA / Pattern Registry と統合した探索
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : str
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        react_planner : Any
            ReActPlanner インスタンス
        available_minis : List[str]
            利用可能なMiniのリスト
        patterns : Optional[List[Dict[str, Any]]]
            Good Pattern のリスト（Noneの場合はPattern Registryから取得）
        
        Returns
        -------
        List[TreeOfThoughtsBranch]
            探索結果のブランチリスト
        """
        logger.info(f"[GFlowNetExplorer] Starting exploration: {task_type} (NoStall OS integrated)")
        
        # Pattern Registryからパターンを取得（指定されていない場合）
        if patterns is None and self.pattern_registry:
            try:
                good_patterns = self.pattern_registry.get_good_patterns()
                patterns = good_patterns
                logger.debug(f"[GFlowNetExplorer] Loaded {len(patterns)} patterns from Pattern Registry")
            except Exception as e:
                logger.warning(f"[GFlowNetExplorer] Failed to load patterns: {e}")
                patterns = []
        elif patterns is None:
            patterns = []
        
        # 1. ReActPlanner で複数の計画候補を生成（HSA統合）
        plans = self._generate_plan_candidates(
            task_type, target, metadata, react_planner, available_minis, patterns
        )
        
        # 2. 各計画を並列実行（ZeroToken v2統合 + Mini Language）
        branches = []
        for i, plan in enumerate(plans[:self.num_branches]):
            branch = TreeOfThoughtsBranch(
                branch_id=f"branch_{i}_{task_type}",
                plan=plan,
            )
            branches.append(branch)
            
            # Mini Languageで計画を記号化（オプション）
            if self._mini_language and hasattr(plan, 'steps'):
                try:
                    sequence = [
                        {
                            "mini": step.mini_candidate or "unknown",
                            "op": step.subtask,
                            "params": {},
                        }
                        for step in plan.steps if hasattr(step, 'mini_candidate')
                    ]
                    symbols = self._mini_language.encode_sequence(sequence, task_type=task_type)
                    compressed = self._mini_language.compress_sequence(symbols)
                    branch.mini_language_compression = compressed.get("compression_ratio", 0.0)
                    logger.debug(f"[GFlowNetExplorer] Branch {i} compressed: {compressed.get('compression_ratio', 0.0):.2%}")
                except Exception as e:
                    logger.debug(f"[GFlowNetExplorer] Mini Language encoding failed: {e}")
            
            self._execute_branch(branch, task_type, target, metadata)
        
        # 3. 実行結果をスコアリング（Pattern Registry報酬統合）
        scored_branches = self._score_branches(branches)
        
        # 4. GFlowNet でサンプリング（探索政策に応じて調整）
        sampled_branches = self._sample_with_gflownet(scored_branches)
        
        # ADAPTIVE政策の場合、探索結果に基づいてパラメータを調整
        if self.exploration_policy == ExplorationPolicy.ADAPTIVE and sampled_branches:
            self._adaptive_adjustment(sampled_branches, task_type)
        
        # 5. HSA Memoryに探索結果を記録
        if self.hsa_memory and sampled_branches:
            best_branch = max(sampled_branches, key=lambda b: b.score)
            try:
                plan_steps = best_branch.plan.steps if hasattr(best_branch.plan, 'steps') else []
                self.hsa_memory.append_event(
                    task_type=task_type,
                    mini_sequence=[step.mini_candidate or "unknown" for step in plan_steps if hasattr(step, 'mini_candidate')],
                    success=best_branch.status == BranchStatus.SUCCESS,
                    patterns_used=[step.pattern_candidate for step in plan_steps if hasattr(step, 'pattern_candidate') and step.pattern_candidate],
                    self_correct_stats={
                        "count": best_branch.self_correct_count,
                        "recovery_rate": 1.0 if best_branch.self_correct_count > 0 and best_branch.status == BranchStatus.SUCCESS else 0.0,
                    },
                    duration=best_branch.duration_ms,
                )
                logger.debug(f"[GFlowNetExplorer] Exploration result recorded to HSA Memory")
            except Exception as e:
                logger.warning(f"[GFlowNetExplorer] Failed to record to HSA Memory: {e}")
        
        self.branches = sampled_branches
        
        logger.info(
            f"[GFlowNetExplorer] Exploration completed: {len(sampled_branches)} branches sampled, "
            f"best score: {max(b.score for b in sampled_branches):.3f}" if sampled_branches else "no branches"
        )
        
        return sampled_branches
    
    def _generate_plan_candidates(
        self,
        task_type: str,
        target: str,
        metadata: Dict[str, Any],
        react_planner: Any,
        available_minis: List[str],
        patterns: List[Dict[str, Any]],
    ) -> List[Any]:
        """
        複数の計画候補を生成（NoStall OS統合版）
        
        ReActPlanner を複数回呼び出して多様な計画を生成
        HSA Memory から探索ヒントを取得
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : str
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        react_planner : Any
            ReActPlanner インスタンス
        available_minis : List[str]
            利用可能なMiniのリスト
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        List[Plan]
            計画候補のリスト
        """
        plans = []
        
        # HSA Memory から探索ヒントを取得
        hsa_hints = {}
        if self.hsa_memory:
            try:
                task_summary = self.hsa_memory.get_task_summary(task_type)
                if task_summary:
                    hsa_hints = {
                        "typical_steps": task_summary.get("typical_steps", []),
                        "recommended_minis": task_summary.get("top_minis", []),
                        "danger_patterns": task_summary.get("bad_patterns", []),
                    }
                    logger.info(f"[GFlowNetExplorer] HSA hints loaded for {task_type}")
            except Exception as e:
                logger.debug(f"[GFlowNetExplorer] Failed to load HSA hints: {e}")
        
        # 基本計画を生成（HSAヒント付き）
        base_plan = react_planner.plan(
            task_type=task_type,
            target=target,
            metadata={**metadata, "hsa_hints": hsa_hints},
            available_minis=available_minis,
            patterns=patterns,
            strategy_map=None,
        )
        plans.append(base_plan)
        
        # バリエーション1: パターンなしで計画を生成（探索の多様性）
        plans_without_patterns = react_planner.plan(
            task_type=task_type,
            target=target,
            metadata={**metadata, "ignore_patterns": True, "hsa_hints": hsa_hints},
            available_minis=available_minis,
            patterns=[],  # パターンなし
            strategy_map=None,
        )
        plans.append(plans_without_patterns)
        
        # バリエーション2: HSA推奨Miniを優先した計画
        if hsa_hints.get("recommended_minis"):
            recommended_minis = hsa_hints["recommended_minis"][:3]  # Top 3
            plan_with_recommended = react_planner.plan(
                task_type=task_type,
                target=target,
                metadata={**metadata, "prefer_minis": recommended_minis, "hsa_hints": hsa_hints},
                available_minis=recommended_minis + [m for m in available_minis if m not in recommended_minis],
                patterns=patterns,
                strategy_map=None,
            )
            plans.append(plan_with_recommended)
        
        # バリエーション3: 最小ステップ数の計画（探索の効率性）
        # （実際の実装では、ステップ数を最小化する計画を生成）
        
        return plans[:self.num_branches]  # 指定されたブランチ数まで
    
    def _execute_branch(
        self,
        branch: TreeOfThoughtsBranch,
        task_type: str,
        target: str,
        metadata: Dict[str, Any],
    ) -> None:
        """
        ブランチを実行（NoStall OS統合版）
        
        ZeroTokenRouter を使用して実行し、ZeroToken v2で圧縮
        Self-Correctと協調してリカバリ
        
        Parameters
        ----------
        branch : TreeOfThoughtsBranch
            ブランチ
        task_type : str
            タスクタイプ
        target : str
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        """
        import time
        start_time = time.time()
        
        try:
            if not self.zero_token_router:
                # ZeroTokenRouterがない場合は簡易実行
                steps = branch.plan.steps_in_order() if hasattr(branch.plan, 'steps_in_order') else []
                branch.step_count = len(steps)
                branch.pattern_usage_count = sum(
                    1 for step in steps if hasattr(step, 'pattern_candidate') and step.pattern_candidate
                )
                branch.status = BranchStatus.SUCCESS if branch.step_count > 0 else BranchStatus.FAILED
            else:
                # ZeroTokenRouterを使用して実行
                from .zero_token_types import ZeroTokenRequest
                
                # 計画の最初のステップからリクエストを構築
                steps = branch.plan.steps if hasattr(branch.plan, 'steps') else []
                if not steps:
                    branch.status = BranchStatus.FAILED
                    return
                
                # 最初のステップからリクエストを作成
                first_step = steps[0]
                op = first_step.mini_candidate or "clarify"
                
                request = ZeroTokenRequest(
                    op=op,
                    intent=task_type,
                    args={
                        "target": target,
                        **metadata,
                        "plan": branch.plan.model_dump() if hasattr(branch.plan, 'model_dump') else {},
                    },
                    mode="zero_token",
                )
                
                # ZeroToken v2で圧縮（エンコーダーがある場合）
                if self._latent_encoder:
                    latent_request = self._latent_encoder.encode(request.model_dump() if hasattr(request, 'model_dump') else request.dict())
                    logger.debug(f"[GFlowNetExplorer] Request compressed: {latent_request.get('compression_ratio', 0.0):.2%}")
                
                # ループを実行
                history, step_durations, pattern_usage, plan_info, zero_token_stats = self.zero_token_router.execute_loop(
                    request,
                    max_iterations=10,
                    use_planning=False,  # 既に計画があるので
                )
                
                # 実行結果を記録
                branch.execution_history = [
                    h.model_dump() if hasattr(h, 'model_dump') else h.dict() if hasattr(h, 'dict') else h
                    for h in history
                ]
                branch.step_count = len(history)
                branch.duration_ms = (time.time() - start_time) * 1000
                
                # パターン使用数をカウント
                branch.pattern_usage_count = sum(
                    1 for pu in pattern_usage if pu.get("pattern_applied", False)
                ) if pattern_usage else 0
                
                # Self-Correct発動回数をカウント
                branch.self_correct_count = sum(
                    1 for step in branch.execution_history
                    if step.get("data", {}).get("self_check", {}).get("ok") == False
                )
                
                # 成功判定
                if history:
                    last_step = history[-1]
                    final_status = last_step.next if hasattr(last_step, 'next') else last_step.get("next", "unknown")
                    if final_status == "done":
                        branch.status = BranchStatus.SUCCESS
                    else:
                        branch.status = BranchStatus.FAILED
                else:
                    branch.status = BranchStatus.FAILED
                
                # ZeroToken統計を記録
                if zero_token_stats:
                    branch.zero_token_savings = zero_token_stats.get("saving_ratio", 0.0)
            
        except Exception as e:
            logger.error(f"[GFlowNetExplorer] Branch execution failed: {e}")
            branch.status = BranchStatus.FAILED
            branch.duration_ms = (time.time() - start_time) * 1000
    
    def _score_branches(
        self,
        branches: List[TreeOfThoughtsBranch],
    ) -> List[TreeOfThoughtsBranch]:
        """
        ブランチをスコアリング（NoStall OS統合版）
        
        スコア = (
            w1 * success_rate +
            w2 * pattern_usage_rate +
            w3 * (1 / step_count) +
            w4 * self_correct_score +
            w5 * zero_token_savings +  # ZeroToken v2削減率
            w6 * pattern_reward  # Pattern Registryからの報酬
        )
        
        Parameters
        ----------
        branches : List[TreeOfThoughtsBranch]
            ブランチのリスト
        
        Returns
        -------
        List[TreeOfThoughtsBranch]
            スコアリング済みブランチのリスト
        """
        weights = {
            "success": 0.3,
            "pattern_usage": 0.25,
            "step_efficiency": 0.15,
            "self_correct": 0.1,
            "zero_token": 0.1,  # ZeroToken v2削減率
            "pattern_reward": 0.1,  # Pattern Registry報酬
        }
        
        for branch in branches:
            # 成功率
            success_score = 1.0 if branch.status == BranchStatus.SUCCESS else 0.0
            
            # パターン使用率
            pattern_usage_rate = (
                branch.pattern_usage_count / branch.step_count
                if branch.step_count > 0 else 0.0
            )
            
            # ステップ効率（少ない方が良い）
            step_efficiency = (
                1.0 / branch.step_count if branch.step_count > 0 else 0.0
            )
            
            # Self-Correct スコア（発動回数が適度な方が良い）
            self_correct_score = min(1.0, branch.self_correct_count / 2.0)
            
            # ZeroToken v2削減率スコア
            zero_token_score = getattr(branch, 'zero_token_savings', 0.0)
            
            # Pattern Registryからの報酬
            pattern_reward = 0.0
            if self.pattern_registry and branch.pattern_usage_count > 0:
                # 使用されたパターンの平均成功率を報酬として使用
                used_patterns = []
                for step in (branch.plan.steps if hasattr(branch.plan, 'steps') else []):
                    if hasattr(step, 'pattern_candidate') and step.pattern_candidate:
                        pattern = self.pattern_registry.patterns.get(step.pattern_candidate)
                        if pattern:
                            used_patterns.append(pattern)
                
                if used_patterns:
                    avg_success_rate = sum(
                        p.get("success_rate", 0.0) for p in used_patterns
                    ) / len(used_patterns)
                    pattern_reward = avg_success_rate
            
            # 統合スコア
            branch.score = (
                weights["success"] * success_score +
                weights["pattern_usage"] * pattern_usage_rate +
                weights["step_efficiency"] * step_efficiency +
                weights["self_correct"] * self_correct_score +
                weights["zero_token"] * zero_token_score +
                weights["pattern_reward"] * pattern_reward
            )
        
        # スコアでソート
        branches.sort(key=lambda b: b.score, reverse=True)
        
        logger.info(
            f"[GFlowNetExplorer] Scored {len(branches)} branches, "
            f"best score: {branches[0].score:.3f}" if branches else "no branches"
        )
        
        return branches
    
    def _sample_with_gflownet(
        self,
        branches: List[TreeOfThoughtsBranch],
    ) -> List[TreeOfThoughtsBranch]:
        """
        GFlowNet で高スコアブランチを優先サンプリング
        
        スコアに基づいて確率的にサンプリング
        
        Parameters
        ----------
        branches : List[TreeOfThoughtsBranch]
            スコアリング済みブランチのリスト
        
        Returns
        -------
        List[TreeOfThoughtsBranch]
            サンプリングされたブランチのリスト
        """
        if not branches:
            return []
        
        # スコアを正規化（ソフトマックス）
        scores = [b.score for b in branches]
        max_score = max(scores) if scores else 1.0
        
        # 温度付きソフトマックス
        exp_scores = [
            math.exp((s - max_score) / self.sampling_temperature)
            for s in scores
        ]
        sum_exp = sum(exp_scores)
        probabilities = [exp / sum_exp for exp in exp_scores]
        
        # サンプリング（高スコアのブランチを優先）
        sampled = []
        for i, branch in enumerate(branches):
            # 確率に基づいてサンプリング
            if random.random() < probabilities[i] * 2:  # 2倍してサンプリング率を上げる
                sampled.append(branch)
        
        # 最低1つはサンプリング
        if not sampled:
            sampled = [branches[0]]  # 最高スコアのブランチ
        
        logger.info(
            f"[GFlowNetExplorer] Sampled {len(sampled)} branches from {len(branches)} candidates"
        )
        
        return sampled
    
    def get_best_branch(self) -> Optional[TreeOfThoughtsBranch]:
        """
        最良のブランチを取得
        
        Returns
        -------
        Optional[TreeOfThoughtsBranch]
            最良のブランチ（スコアが最高のもの）
        """
        if not self.branches:
            return None
        
        return max(self.branches, key=lambda b: b.score)
    
    def _adaptive_adjustment(
        self,
        sampled_branches: List[TreeOfThoughtsBranch],
        task_type: str,
    ) -> None:
        """
        ADAPTIVE政策: 探索結果に基づいてパラメータを自動調整
        
        Parameters
        ----------
        sampled_branches : List[TreeOfThoughtsBranch]
            サンプリングされたブランチ
        task_type : str
            タスクタイプ
        """
        if not sampled_branches:
            return
        
        # 成功率を計算
        success_count = sum(1 for b in sampled_branches if b.status == BranchStatus.SUCCESS)
        success_rate = success_count / len(sampled_branches)
        
        # 平均スコアを計算
        avg_score = sum(b.score for b in sampled_branches) / len(sampled_branches)
        
        # HSA Memoryから過去の成功率を取得
        past_success_rate = 0.5  # デフォルト
        if self.hsa_memory:
            try:
                task_summary = self.hsa_memory.get_task_summary(task_type)
                past_success_rate = task_summary.get("success_rate", 0.5)
            except Exception:
                pass
        
        # 調整ロジック
        # 成功率が低い or スコアが低い → 探索を強化（温度を上げる、ブランチ数を増やす）
        # 成功率が高い and スコアが高い → 収束を強化（温度を下げる、ブランチ数を減らす）
        
        if success_rate < 0.5 or avg_score < 0.5:
            # 探索を強化
            self.sampling_temperature = min(self.sampling_temperature * 1.1, 2.0)
            self.num_branches = min(self.num_branches + 1, 10)
            logger.info(
                f"[GFlowNetExplorer] Adaptive adjustment: Increased exploration "
                f"(temp={self.sampling_temperature:.2f}, branches={self.num_branches})"
            )
        elif success_rate > 0.8 and avg_score > 0.7 and past_success_rate > 0.7:
            # 収束を強化
            self.sampling_temperature = max(self.sampling_temperature * 0.95, 0.5)
            self.num_branches = max(self.num_branches - 1, 2)
            logger.info(
                f"[GFlowNetExplorer] Adaptive adjustment: Increased convergence "
                f"(temp={self.sampling_temperature:.2f}, branches={self.num_branches})"
            )


        # （実際の実装では、ステップ数を最小化する計画を生成）
        
        return plans[:self.num_branches]  # 指定されたブランチ数まで
    
    def _execute_branch(
        self,
        branch: TreeOfThoughtsBranch,
        task_type: str,
        target: str,
        metadata: Dict[str, Any],
    ) -> None:
        """
        ブランチを実行（NoStall OS統合版）
        
        ZeroTokenRouter を使用して実行し、ZeroToken v2で圧縮
        Self-Correctと協調してリカバリ
        
        Parameters
        ----------
        branch : TreeOfThoughtsBranch
            ブランチ
        task_type : str
            タスクタイプ
        target : str
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        """
        import time
        start_time = time.time()
        
        try:
            if not self.zero_token_router:
                # ZeroTokenRouterがない場合は簡易実行
                steps = branch.plan.steps_in_order() if hasattr(branch.plan, 'steps_in_order') else []
                branch.step_count = len(steps)
                branch.pattern_usage_count = sum(
                    1 for step in steps if hasattr(step, 'pattern_candidate') and step.pattern_candidate
                )
                branch.status = BranchStatus.SUCCESS if branch.step_count > 0 else BranchStatus.FAILED
            else:
                # ZeroTokenRouterを使用して実行
                from .zero_token_types import ZeroTokenRequest
                
                # 計画の最初のステップからリクエストを構築
                steps = branch.plan.steps if hasattr(branch.plan, 'steps') else []
                if not steps:
                    branch.status = BranchStatus.FAILED
                    return
                
                # 最初のステップからリクエストを作成
                first_step = steps[0]
                op = first_step.mini_candidate or "clarify"
                
                request = ZeroTokenRequest(
                    op=op,
                    intent=task_type,
                    args={
                        "target": target,
                        **metadata,
                        "plan": branch.plan.model_dump() if hasattr(branch.plan, 'model_dump') else {},
                    },
                    mode="zero_token",
                )
                
                # ZeroToken v2で圧縮（エンコーダーがある場合）
                if self._latent_encoder:
                    latent_request = self._latent_encoder.encode(request.model_dump() if hasattr(request, 'model_dump') else request.dict())
                    logger.debug(f"[GFlowNetExplorer] Request compressed: {latent_request.get('compression_ratio', 0.0):.2%}")
                
                # ループを実行
                history, step_durations, pattern_usage, plan_info, zero_token_stats = self.zero_token_router.execute_loop(
                    request,
                    max_iterations=10,
                    use_planning=False,  # 既に計画があるので
                )
                
                # 実行結果を記録
                branch.execution_history = [
                    h.model_dump() if hasattr(h, 'model_dump') else h.dict() if hasattr(h, 'dict') else h
                    for h in history
                ]
                branch.step_count = len(history)
                branch.duration_ms = (time.time() - start_time) * 1000
                
                # パターン使用数をカウント
                branch.pattern_usage_count = sum(
                    1 for pu in pattern_usage if pu.get("pattern_applied", False)
                ) if pattern_usage else 0
                
                # Self-Correct発動回数をカウント
                branch.self_correct_count = sum(
                    1 for step in branch.execution_history
                    if step.get("data", {}).get("self_check", {}).get("ok") == False
                )
                
                # 成功判定
                if history:
                    last_step = history[-1]
                    final_status = last_step.next if hasattr(last_step, 'next') else last_step.get("next", "unknown")
                    if final_status == "done":
                        branch.status = BranchStatus.SUCCESS
                    else:
                        branch.status = BranchStatus.FAILED
                else:
                    branch.status = BranchStatus.FAILED
                
                # ZeroToken統計を記録
                if zero_token_stats:
                    branch.zero_token_savings = zero_token_stats.get("saving_ratio", 0.0)
            
        except Exception as e:
            logger.error(f"[GFlowNetExplorer] Branch execution failed: {e}")
            branch.status = BranchStatus.FAILED
            branch.duration_ms = (time.time() - start_time) * 1000
    
    def _score_branches(
        self,
        branches: List[TreeOfThoughtsBranch],
    ) -> List[TreeOfThoughtsBranch]:
        """
        ブランチをスコアリング（NoStall OS統合版）
        
        スコア = (
            w1 * success_rate +
            w2 * pattern_usage_rate +
            w3 * (1 / step_count) +
            w4 * self_correct_score +
            w5 * zero_token_savings +  # ZeroToken v2削減率
            w6 * pattern_reward  # Pattern Registryからの報酬
        )
        
        Parameters
        ----------
        branches : List[TreeOfThoughtsBranch]
            ブランチのリスト
        
        Returns
        -------
        List[TreeOfThoughtsBranch]
            スコアリング済みブランチのリスト
        """
        weights = {
            "success": 0.3,
            "pattern_usage": 0.25,
            "step_efficiency": 0.15,
            "self_correct": 0.1,
            "zero_token": 0.1,  # ZeroToken v2削減率
            "pattern_reward": 0.1,  # Pattern Registry報酬
        }
        
        for branch in branches:
            # 成功率
            success_score = 1.0 if branch.status == BranchStatus.SUCCESS else 0.0
            
            # パターン使用率
            pattern_usage_rate = (
                branch.pattern_usage_count / branch.step_count
                if branch.step_count > 0 else 0.0
            )
            
            # ステップ効率（少ない方が良い）
            step_efficiency = (
                1.0 / branch.step_count if branch.step_count > 0 else 0.0
            )
            
            # Self-Correct スコア（発動回数が適度な方が良い）
            self_correct_score = min(1.0, branch.self_correct_count / 2.0)
            
            # ZeroToken v2削減率スコア
            zero_token_score = getattr(branch, 'zero_token_savings', 0.0)
            
            # Pattern Registryからの報酬
            pattern_reward = 0.0
            if self.pattern_registry and branch.pattern_usage_count > 0:
                # 使用されたパターンの平均成功率を報酬として使用
                used_patterns = []
                for step in (branch.plan.steps if hasattr(branch.plan, 'steps') else []):
                    if hasattr(step, 'pattern_candidate') and step.pattern_candidate:
                        pattern = self.pattern_registry.patterns.get(step.pattern_candidate)
                        if pattern:
                            used_patterns.append(pattern)
                
                if used_patterns:
                    avg_success_rate = sum(
                        p.get("success_rate", 0.0) for p in used_patterns
                    ) / len(used_patterns)
                    pattern_reward = avg_success_rate
            
            # 統合スコア
            branch.score = (
                weights["success"] * success_score +
                weights["pattern_usage"] * pattern_usage_rate +
                weights["step_efficiency"] * step_efficiency +
                weights["self_correct"] * self_correct_score +
                weights["zero_token"] * zero_token_score +
                weights["pattern_reward"] * pattern_reward
            )
        
        # スコアでソート
        branches.sort(key=lambda b: b.score, reverse=True)
        
        logger.info(
            f"[GFlowNetExplorer] Scored {len(branches)} branches, "
            f"best score: {branches[0].score:.3f}" if branches else "no branches"
        )
        
        return branches
    
    def _sample_with_gflownet(
        self,
        branches: List[TreeOfThoughtsBranch],
    ) -> List[TreeOfThoughtsBranch]:
        """
        GFlowNet で高スコアブランチを優先サンプリング
        
        スコアに基づいて確率的にサンプリング
        
        Parameters
        ----------
        branches : List[TreeOfThoughtsBranch]
            スコアリング済みブランチのリスト
        
        Returns
        -------
        List[TreeOfThoughtsBranch]
            サンプリングされたブランチのリスト
        """
        if not branches:
            return []
        
        # スコアを正規化（ソフトマックス）
        scores = [b.score for b in branches]
        max_score = max(scores) if scores else 1.0
        
        # 温度付きソフトマックス
        exp_scores = [
            math.exp((s - max_score) / self.sampling_temperature)
            for s in scores
        ]
        sum_exp = sum(exp_scores)
        probabilities = [exp / sum_exp for exp in exp_scores]
        
        # サンプリング（高スコアのブランチを優先）
        sampled = []
        for i, branch in enumerate(branches):
            # 確率に基づいてサンプリング
            if random.random() < probabilities[i] * 2:  # 2倍してサンプリング率を上げる
                sampled.append(branch)
        
        # 最低1つはサンプリング
        if not sampled:
            sampled = [branches[0]]  # 最高スコアのブランチ
        
        logger.info(
            f"[GFlowNetExplorer] Sampled {len(sampled)} branches from {len(branches)} candidates"
        )
        
        return sampled
    
    def get_best_branch(self) -> Optional[TreeOfThoughtsBranch]:
        """
        最良のブランチを取得
        
        Returns
        -------
        Optional[TreeOfThoughtsBranch]
            最良のブランチ（スコアが最高のもの）
        """
        if not self.branches:
            return None
        
        return max(self.branches, key=lambda b: b.score)
    
    def _adaptive_adjustment(
        self,
        sampled_branches: List[TreeOfThoughtsBranch],
        task_type: str,
    ) -> None:
        """
        ADAPTIVE政策: 探索結果に基づいてパラメータを自動調整
        
        Parameters
        ----------
        sampled_branches : List[TreeOfThoughtsBranch]
            サンプリングされたブランチ
        task_type : str
            タスクタイプ
        """
        if not sampled_branches:
            return
        
        # 成功率を計算
        success_count = sum(1 for b in sampled_branches if b.status == BranchStatus.SUCCESS)
        success_rate = success_count / len(sampled_branches)
        
        # 平均スコアを計算
        avg_score = sum(b.score for b in sampled_branches) / len(sampled_branches)
        
        # HSA Memoryから過去の成功率を取得
        past_success_rate = 0.5  # デフォルト
        if self.hsa_memory:
            try:
                task_summary = self.hsa_memory.get_task_summary(task_type)
                past_success_rate = task_summary.get("success_rate", 0.5)
            except Exception:
                pass
        
        # 調整ロジック
        # 成功率が低い or スコアが低い → 探索を強化（温度を上げる、ブランチ数を増やす）
        # 成功率が高い and スコアが高い → 収束を強化（温度を下げる、ブランチ数を減らす）
        
        if success_rate < 0.5 or avg_score < 0.5:
            # 探索を強化
            self.sampling_temperature = min(self.sampling_temperature * 1.1, 2.0)
            self.num_branches = min(self.num_branches + 1, 10)
            logger.info(
                f"[GFlowNetExplorer] Adaptive adjustment: Increased exploration "
                f"(temp={self.sampling_temperature:.2f}, branches={self.num_branches})"
            )
        elif success_rate > 0.8 and avg_score > 0.7 and past_success_rate > 0.7:
            # 収束を強化
            self.sampling_temperature = max(self.sampling_temperature * 0.95, 0.5)
            self.num_branches = max(self.num_branches - 1, 2)
            logger.info(
                f"[GFlowNetExplorer] Adaptive adjustment: Increased convergence "
                f"(temp={self.sampling_temperature:.2f}, branches={self.num_branches})"
            )
