"""
react_planner.py
ReAct + Symbolic Planning - 推論と記号実行の統合

Commander が思考（Thought）を出してから実行プランを立てる
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pydantic import BaseModel
import logging

logger = logging.getLogger("react_planner")


class PlanningMode(Enum):
    """計画モード"""
    SIMPLE = "simple"  # シンプルな計画
    REACT = "react"  # ReAct スタイル
    SYMBOLIC = "symbolic"  # 記号ベース


@dataclass
class Thought:
    """
    思考（ReAct の Thought）
    
    Attributes
    ----------
    content : str
        思考内容
    reasoning : str
        推論過程
    confidence : float
        信頼度（0.0-1.0）
    """
    content: str
    reasoning: str = ""
    confidence: float = 0.8


class PlanStep(BaseModel):
    """
    計画ステップ（Pydanticモデル）
    
    ZeroTokenRouter と綺麗に繋ぐための統一インターフェース
    """
    id: str
    subtask: str
    candidates: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    mini_candidate: Optional[str] = None
    pattern_candidate: Optional[str] = None
    priority: int = 5


@dataclass
class SubTask:
    """
    サブタスク
    
    Attributes
    ----------
    id : str
        タスクID
    description : str
        説明
    mini_candidate : Optional[str]
        推奨Mini
    pattern_candidate : Optional[str]
        推奨パターンハッシュ
    priority : int
        優先度（高いほど優先）
    dependencies : List[str]
        依存するタスクIDのリスト
    """
    id: str
    description: str
    mini_candidate: Optional[str] = None
    pattern_candidate: Optional[str] = None
    priority: int = 5
    dependencies: List[str] = None
    
    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = []


class Plan(BaseModel):
    """
    実行プラン（Pydanticモデル）
    
    ZeroTokenRouter が使う統一インターフェース
    """
    task_type: str
    steps: List[PlanStep]
    thought: Optional[str] = None
    confidence: float = 0.8
    
    def steps_in_order(self) -> List[PlanStep]:
        """
        依存関係を解決した順番でステップを返す
        
        Returns
        -------
        List[PlanStep]
            順序付けられたステップのリスト
        """
        ordered = []
        remaining = self.steps.copy()
        completed_ids = set()
        
        while remaining:
            # 依存関係が解決されたステップを探す
            ready = [
                step for step in remaining
                if all(dep_id in completed_ids for dep_id in step.dependencies)
            ]
            
            if not ready:
                # 循環依存の可能性がある場合は優先度でソート
                ready = sorted(remaining, key=lambda s: s.priority, reverse=True)
                ready = [ready[0]] if ready else []
            
            # 優先度でソート
            ready.sort(key=lambda s: s.priority, reverse=True)
            
            for step in ready:
                ordered.append(step)
                completed_ids.add(step.id)
                remaining.remove(step)
        
        return ordered


@dataclass
class ExecutionPlan:
    """
    実行プラン
    
    Attributes
    ----------
    thought : Thought
        思考
    sub_tasks : List[SubTask]
        サブタスクのリスト
    estimated_steps : int
        推定ステップ数
    confidence : float
        プランの信頼度
    """
    thought: Thought
    sub_tasks: List[SubTask]
    estimated_steps: int
    confidence: float = 0.8


class ReActPlanner:
    """
    ReAct + Symbolic Planning プランナー
    
    Commander が思考を出してから実行プランを立てる
    """
    
    def __init__(
        self,
        use_pattern_registry: bool = True,
        use_strategy_map: bool = True,
    ):
        """
        Parameters
        ----------
        use_pattern_registry : bool
            Pattern Registry を使用するか
        use_strategy_map : bool
            Strategy Map を使用するか
        """
        self.use_pattern_registry = use_pattern_registry
        self.use_strategy_map = use_strategy_map
        
        # HSA Memory の初期化（planning hints用）
        self._hsa_memory = None
        try:
            from .hsa_memory import HSAMemory
            self._hsa_memory = HSAMemory()
            logger.info("[ReActPlanner] HSA Memory enabled")
        except ImportError:
            logger.warning("[ReActPlanner] HSA Memory not available")
    
    def plan(
        self,
        task_type: str,
        target: Optional[str],
        metadata: Dict[str, Any],
        available_minis: List[str],
        patterns: List[Dict[str, Any]],
        strategy_map: Optional[Any] = None,
    ) -> Plan:
        """
        実行プランを立てる
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : Optional[str]
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        available_minis : List[str]
            利用可能なMiniのリスト
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        strategy_map : Optional[Any]
            Strategy Map インスタンス
        
        Returns
        -------
        ExecutionPlan
            実行プラン
        """
        # Step 0: HSA Memory から planning hints を取得
        planning_hints = {}
        if self._hsa_memory:
            try:
                task_summary = self._hsa_memory.get_task_summary(task_type)
                planning_hints = {
                    "typical_steps": task_summary.get("typical_steps", []),
                    "top_minis": task_summary.get("top_minis", []),
                    "bad_patterns": task_summary.get("bad_patterns", []),
                    "success_rate": task_summary.get("success_rate", 0.0),
                }
                logger.info(
                    f"[ReActPlanner] Retrieved planning hints from HSA: "
                    f"typical_steps={len(planning_hints['typical_steps'])}, "
                    f"success_rate={planning_hints['success_rate']:.2f}"
                )
            except Exception as e:
                logger.warning(f"[ReActPlanner] Failed to get planning hints from HSA: {e}")
        
        # Step 1: ReAct 風に思考を出す（planning hints を参照）
        thought = self._generate_thought(task_type, target, metadata, patterns, planning_hints)
        
        # Step 2: サブタスクを生成（planning hints を参照）
        sub_tasks = self._generate_subtasks(
            thought, task_type, target, metadata, patterns, strategy_map, planning_hints
        )
        
        # Step 2: サブタスクをMini/Patternにマッピング
        mapped_sub_tasks = self._map_to_minis_and_patterns(
            sub_tasks, available_minis, patterns
        )
        
        # Step 3: 過剰分解を検出・統合
        optimized_sub_tasks = self._optimize_subtasks(mapped_sub_tasks, task_type, patterns)
        
        # Step 4: 依存関係を解決して順序付け
        ordered_sub_tasks = self._resolve_dependencies(optimized_sub_tasks)
        
        # PlanStep に変換
        plan_steps = []
        for sub_task in ordered_sub_tasks:
            plan_step = PlanStep(
                id=sub_task.id,
                subtask=sub_task.description,
                candidates=[sub_task.mini_candidate] if sub_task.mini_candidate else [],
                dependencies=sub_task.dependencies,
                mini_candidate=sub_task.mini_candidate,
                pattern_candidate=sub_task.pattern_candidate,
                priority=sub_task.priority,
            )
            plan_steps.append(plan_step)
        
        # プランの信頼度を計算
        confidence = self._calculate_plan_confidence(
            thought, ordered_sub_tasks, patterns
        )
        
        return Plan(
            task_type=task_type,
            steps=plan_steps,
            thought=thought.content,
            confidence=confidence,
        )
    
    def _generate_thought(
        self,
        task_type: str,
        target: Optional[str],
        metadata: Dict[str, Any],
        patterns: List[Dict[str, Any]],
        planning_hints: Optional[Dict[str, Any]] = None,
    ) -> Thought:
        """
        思考を生成（ReAct スタイル）
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : Optional[str]
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        Thought
            思考
        """
        # 過去のパターンを参照
        relevant_patterns = [
            p for p in patterns
            if self._is_pattern_relevant(p, task_type, metadata)
        ]
        
        # HSA の planning hints を参照
        if planning_hints and planning_hints.get("typical_steps"):
            # HSA から典型的なステップ列を取得
            typical_steps = planning_hints["typical_steps"]
            success_rate = planning_hints.get("success_rate", 0.0)
            
            content = (
                f"Task: {task_type}. "
                f"Found typical steps from HSA: {' → '.join(typical_steps)}. "
                f"Historical success rate: {success_rate:.1%}. "
                f"Will follow this proven approach."
            )
            reasoning = (
                f"HSA Memory indicates this task type has {success_rate:.1%} success rate "
                f"with typical steps: {' → '.join(typical_steps)}. "
                f"Using HSA insights for planning."
            )
            confidence = min(0.9, 0.6 + success_rate * 0.3)  # 成功率に基づいて信頼度を調整
        elif relevant_patterns:
            # 過去の成功パターンがある場合
            best_pattern = max(
                relevant_patterns,
                key=lambda p: p.get("success_rate", 0.0) * p.get("avg_confidence", 0.0)
            )
            pattern_seq = best_pattern.get("step_sequence", [])
            
            content = (
                f"Task: {task_type}. "
                f"Found successful pattern: {' → '.join(pattern_seq)}. "
                f"Will follow similar approach."
            )
            reasoning = (
                f"Pattern {best_pattern.get('pattern_hash', 'unknown')[:16]} "
                f"has success rate {best_pattern.get('success_rate', 0.0):.1%} "
                f"and confidence {best_pattern.get('avg_confidence', 0.0):.2f}. "
                f"Using this as reference."
            )
            confidence = best_pattern.get("avg_confidence", 0.8)
        else:
            # パターンがない場合は標準的な思考
            content = (
                f"Task: {task_type}. "
                f"No previous pattern found. "
                f"Will use standard approach: clarify → check → generate → verify."
            )
            reasoning = "No historical pattern available, using default workflow."
            confidence = 0.6
        
        return Thought(
            content=content,
            reasoning=reasoning,
            confidence=confidence,
        )
    
    def _is_pattern_relevant(
        self,
        pattern: Dict[str, Any],
        task_type: str,
        metadata: Dict[str, Any],
    ) -> bool:
        """
        パターンが関連しているかチェック
        
        Parameters
        ----------
        pattern : Dict[str, Any]
            パターン情報
        task_type : str
            タスクタイプ
        metadata : Dict[str, Any]
            メタデータ
        
        Returns
        -------
        bool
            関連しているかどうか
        """
        pattern_metadata = pattern.get("metadata", {})
        pattern_task_types = pattern_metadata.get("task_types", [])
        
        # タスクタイプが一致
        if task_type in pattern_task_types or "*" in pattern_task_types:
            return True
        
        return False
    
    def _generate_subtasks(
        self,
        thought: Thought,
        task_type: str,
        target: Optional[str],
        metadata: Dict[str, Any],
        patterns: List[Dict[str, Any]],
        strategy_map: Optional[Any],
        planning_hints: Optional[Dict[str, Any]] = None,
    ) -> List[SubTask]:
        """
        サブタスクを生成
        
        Parameters
        ----------
        thought : Thought
            思考
        task_type : str
            タスクタイプ
        target : Optional[str]
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        strategy_map : Optional[Any]
            Strategy Map インスタンス
        
        Returns
        -------
        List[SubTask]
            サブタスクのリスト
        """
        sub_tasks = []
        
        # HSA の planning hints を参照してサブタスクを生成
        if planning_hints and planning_hints.get("typical_steps"):
            # 典型的なステップ列からサブタスクを生成
            typical_steps = planning_hints["typical_steps"]
            top_minis = planning_hints.get("top_minis", [])
            
            for i, step_name in enumerate(typical_steps):
                # step_name から Mini を推測
                mini_candidate = None
                if top_minis and i < len(top_minis):
                    mini_candidate = top_minis[i]
                else:
                    # デフォルトの推測
                    step_lower = step_name.lower()
                    if "clarify" in step_lower:
                        mini_candidate = "clarify"
                    elif "generate" in step_lower or "code" in step_lower:
                        mini_candidate = "generate"
                    elif "check" in step_lower or "verify" in step_lower:
                        mini_candidate = "check"
                    elif "fix" in step_lower:
                        mini_candidate = "fix"
                
                sub_task = SubTask(
                    id=f"hsa_step_{i}",
                    description=f"{step_name} (from HSA typical pattern)",
                    mini_candidate=mini_candidate,
                    priority=10 - i,  # 最初のステップほど優先度が高い
                    dependencies=[f"hsa_step_{i-1}"] if i > 0 else [],
                )
                sub_tasks.append(sub_task)
            
            logger.info(f"[ReActPlanner] Generated {len(sub_tasks)} subtasks from HSA typical steps")
        
        # HSA のヒントがない、または標準的なタスクタイプの場合は従来のロジック
        if not sub_tasks:
            # タスクタイプに応じた標準的なサブタスクを生成
            if task_type == "create_mini":
                sub_tasks = [
                    SubTask(
                        id="clarify_requirements",
                        description="Clarify mini requirements and specifications",
                        mini_candidate="clarify",
                        priority=10,
                    ),
                    SubTask(
                        id="generate_code",
                        description="Generate mini code",
                        mini_candidate="generate",
                        priority=8,
                        dependencies=["clarify_requirements"],
                    ),
                    SubTask(
                        id="verify_code",
                        description="Verify generated code",
                        mini_candidate="check",
                        priority=6,
                        dependencies=["generate_code"],
                    ),
                ]
            elif task_type == "fix_error":
                sub_tasks = [
                    SubTask(
                        id="identify_error",
                        description="Identify the error",
                        mini_candidate="check",
                        priority=10,
                    ),
                    SubTask(
                        id="fix_error",
                        description="Fix the error",
                        mini_candidate="fix",
                        priority=8,
                        dependencies=["identify_error"],
                    ),
                    SubTask(
                        id="verify_fix",
                        description="Verify the fix",
                        mini_candidate="check",
                        priority=6,
                        dependencies=["fix_error"],
                    ),
                ]
            else:
                # デフォルト：標準的なワークフロー
                sub_tasks = [
                    SubTask(
                        id="clarify",
                        description="Clarify task requirements",
                        mini_candidate="clarify",
                        priority=10,
                    ),
                    SubTask(
                        id="execute",
                        description="Execute the task",
                        mini_candidate="generate",
                        priority=8,
                        dependencies=["clarify"],
                    ),
                    SubTask(
                        id="verify",
                        description="Verify the result",
                        mini_candidate="check",
                        priority=6,
                        dependencies=["execute"],
                    ),
                ]
        # Strategy Map から最適ルートを参照
        if strategy_map and self.use_strategy_map:
            try:
                # Strategy Map から最適ルートを取得（簡易版）
                # 実際の実装では strategy_map.get_optimal_route() などを呼ぶ
                pass
            except Exception as e:
                logger.warning(f"[ReActPlanner] Strategy Map access failed: {e}")
        
        return sub_tasks
    
    def _map_to_minis_and_patterns(
        self,
        sub_tasks: List[SubTask],
        available_minis: List[str],
        patterns: List[Dict[str, Any]],
    ) -> List[SubTask]:
        """
        サブタスクをMini/Patternにマッピング
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        available_minis : List[str]
            利用可能なMiniのリスト
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        List[SubTask]
            マッピング済みサブタスクのリスト
        """
        mapped = []
        
        for sub_task in sub_tasks:
            # Mini候補を検証
            if sub_task.mini_candidate and sub_task.mini_candidate.lower() not in [m.lower() for m in available_minis]:
                # 利用可能なMiniに置き換え
                sub_task.mini_candidate = self._find_alternative_mini(
                    sub_task.mini_candidate, available_minis
                )
            
            # パターン候補を検索
            if patterns:
                pattern_candidate = self._find_matching_pattern(
                    sub_task, patterns
                )
                if pattern_candidate:
                    sub_task.pattern_candidate = pattern_candidate
        
            mapped.append(sub_task)
        
        return mapped
    
    def _find_alternative_mini(
        self,
        preferred_mini: str,
        available_minis: List[str],
    ) -> Optional[str]:
        """
        代替Miniを検索
        
        Parameters
        ----------
        preferred_mini : str
            希望するMini
        available_minis : List[str]
            利用可能なMiniのリスト
        
        Returns
        -------
        Optional[str]
            代替Mini（見つからない場合はNone）
        """
        # 簡易版：最初の利用可能なMiniを返す
        if available_minis:
            return available_minis[0]
        return None
    
    def _find_matching_pattern(
        self,
        sub_task: SubTask,
        patterns: List[Dict[str, Any]],
    ) -> Optional[str]:
        """
        マッチするパターンを検索
        
        Parameters
        ----------
        sub_task : SubTask
            サブタスク
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        Optional[str]
            パターンハッシュ（見つからない場合はNone）
        """
        # サブタスクのMini候補がパターンに含まれているかチェック
        for pattern in patterns:
            step_sequence = pattern.get("step_sequence", [])
            if sub_task.mini_candidate and sub_task.mini_candidate.lower() in [s.lower() for s in step_sequence]:
                return pattern.get("pattern_hash")
        
        return None
    
    def _resolve_dependencies(
        self,
        sub_tasks: List[SubTask],
    ) -> List[SubTask]:
        """
        依存関係を解決して順序付け
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        
        Returns
        -------
        List[SubTask]
            順序付けられたサブタスクのリスト
        """
        # トポロジカルソート（簡易版）
        ordered = []
        remaining = sub_tasks.copy()
        completed_ids = set()
        
        while remaining:
            # 依存関係が解決されたタスクを探す
            ready = [
                task for task in remaining
                if all(dep_id in completed_ids for dep_id in task.dependencies)
            ]
            
            if not ready:
                # 循環依存の可能性がある場合は優先度でソート
                ready = sorted(remaining, key=lambda t: t.priority, reverse=True)
                ready = [ready[0]] if ready else []
            
            # 優先度でソート
            ready.sort(key=lambda t: t.priority, reverse=True)
            
            for task in ready:
                ordered.append(task)
                completed_ids.add(task.id)
                remaining.remove(task)
        
        return ordered
    
    def _estimate_steps(self, sub_tasks: List[SubTask]) -> int:
        """
        推定ステップ数を計算
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        
        Returns
        -------
        int
            推定ステップ数
        """
        # 各サブタスクが1ステップと仮定（簡易版）
        return len(sub_tasks)
    
    def _calculate_plan_confidence(
        self,
        thought: Thought,
        sub_tasks: List[SubTask],
        patterns: List[Dict[str, Any]],
    ) -> float:
        """
        プランの信頼度を計算
        
        Parameters
        ----------
        thought : Thought
            思考
        sub_tasks : List[SubTask]
            サブタスクのリスト
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        float
            信頼度（0.0-1.0）
        """
        # 思考の信頼度
        thought_confidence = thought.confidence
        
        # パターンマッチ率
        pattern_match_count = sum(
            1 for task in sub_tasks if task.pattern_candidate
        )
        pattern_match_rate = pattern_match_count / len(sub_tasks) if sub_tasks else 0.0
        
        # 統合信頼度
        confidence = thought_confidence * 0.6 + pattern_match_rate * 0.4
        
        return min(1.0, max(0.0, confidence))
    
    def _detect_over_decomposition(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
        patterns: List[Dict[str, Any]],
    ) -> bool:
        """
        過剰分解を検出
        
        平均 + 2σ を超えたら過剰分解と見なす
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        bool
            過剰分解の場合 True
        """
        current_step_count = len(sub_tasks)
        
        # 過去のパターンから平均ステップ数を取得
        relevant_patterns = [
            p for p in patterns
            if self._is_pattern_relevant(p, task_type, {})
        ]
        
        if not relevant_patterns:
            # パターンがない場合は、タスクタイプに応じた標準的なステップ数と比較
            standard_steps = {
                "create_mini": 3,
                "fix_error": 3,
                "env_and_port_check": 4,
                "github_repo_setup": 3,
                "default": 3,
            }
            expected_steps = standard_steps.get(task_type, standard_steps["default"])
            # 標準の2倍以上なら過剰分解
            return current_step_count > expected_steps * 2
        
        # 過去のパターンから平均と標準偏差を計算
        pattern_step_counts = []
        for pattern in relevant_patterns:
            step_seq = pattern.get("step_sequence", [])
            if step_seq:
                pattern_step_counts.append(len(step_seq))
        
        if not pattern_step_counts:
            return False
        
        # 平均と標準偏差を計算
        import statistics
        avg_steps = statistics.mean(pattern_step_counts)
        if len(pattern_step_counts) > 1:
            std_steps = statistics.stdev(pattern_step_counts)
        else:
            std_steps = 0.0
        
        # 平均 + 2σ を超えたら過剰分解
        threshold = avg_steps + 2 * std_steps
        is_over_decomposed = current_step_count > threshold
        
        if is_over_decomposed:
            logger.warning(
                f"[ReActPlanner] Over-decomposition detected: "
                f"{current_step_count} steps (threshold: {threshold:.1f}, avg: {avg_steps:.1f})"
            )
        
        return is_over_decomposed
    
    def _optimize_subtasks(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
        patterns: List[Dict[str, Any]],
    ) -> List[SubTask]:
        """
        サブタスクを最適化（過剰分解の統合・不要ステップのスキップ）
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        List[SubTask]
            最適化されたサブタスクのリスト
        """
        # 過剰分解を検出
        if not self._detect_over_decomposition(sub_tasks, task_type, patterns):
            return sub_tasks
        
        logger.info(f"[ReActPlanner] Optimizing {len(sub_tasks)} subtasks")
        
        # 統合可能なステップを検出
        merged = self._merge_similar_steps(sub_tasks, task_type)
        
        # スキップ可能なステップを検出
        filtered = self._skip_redundant_steps(merged, task_type)
        
        return filtered
    
    def _merge_similar_steps(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
    ) -> List[SubTask]:
        """
        類似ステップを統合
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        
        Returns
        -------
        List[SubTask]
            統合されたサブタスクのリスト
        """
        # 統合ルール
        merge_rules = {
            "env_and_port_check": [
                # envチェックとportチェックを統合
                {
                    "keywords": ["env", "environment"],
                    "merge_with": ["port", "port_check"],
                    "merged_description": "Check environment and port availability",
                    "merged_mini": "check",
                },
            ],
            "github_repo_setup": [
                # リポ作成とpushを統合（可能な場合）
                {
                    "keywords": ["create", "repo"],
                    "merge_with": ["push", "commit"],
                    "merged_description": "Create repository and push initial commit",
                    "merged_mini": "git",
                },
            ],
        }
        
        rules = merge_rules.get(task_type, [])
        if not rules:
            return sub_tasks
        
        merged = []
        i = 0
        while i < len(sub_tasks):
            task = sub_tasks[i]
            merged_task = task
            
            # 統合ルールをチェック
            for rule in rules:
                keywords = rule.get("keywords", [])
                merge_with = rule.get("merge_with", [])
                
                # 現在のタスクがキーワードにマッチするか
                task_desc_lower = task.description.lower()
                if any(kw in task_desc_lower for kw in keywords):
                    # 次のタスクが統合対象かチェック
                    if i + 1 < len(sub_tasks):
                        next_task = sub_tasks[i + 1]
                        next_desc_lower = next_task.description.lower()
                        if any(mw in next_desc_lower for mw in merge_with):
                            # 統合
                            merged_task = SubTask(
                                id=f"{task.id}_merged",
                                description=rule.get("merged_description", task.description),
                                mini_candidate=rule.get("merged_mini", task.mini_candidate),
                                priority=max(task.priority, next_task.priority),
                                dependencies=task.dependencies,
                            )
                            i += 1  # 次のタスクをスキップ
                            logger.info(
                                f"[ReActPlanner] Merged steps: '{task.description}' + '{next_task.description}'"
                            )
                            break
            
            merged.append(merged_task)
            i += 1
        
        return merged
    
    def _skip_redundant_steps(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
    ) -> List[SubTask]:
        """
        冗長なステップをスキップ
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        
        Returns
        -------
        List[SubTask]
            スキップ後のサブタスクのリスト
        """
        # スキップルール（簡易版）
        # 実際の実装では、過去の実行履歴から「すでに成功しているチェック」を判定
        
        filtered = []
        for task in sub_tasks:
            # 重複チェックをスキップ（簡易版）
            task_desc_lower = task.description.lower()
            
            # 同じような説明のタスクが既にある場合はスキップ
            is_redundant = False
            for existing in filtered:
                existing_desc_lower = existing.description.lower()
                # 類似度チェック（簡易版：キーワードの重複）
                task_words = set(task_desc_lower.split())
                existing_words = set(existing_desc_lower.split())
                common_words = task_words & existing_words
                
                if len(common_words) >= 2 and len(task_words) <= 5:
                    # 2つ以上の共通キーワードがあり、短い説明の場合は冗長と見なす
                    is_redundant = True
                    logger.info(
                        f"[ReActPlanner] Skipping redundant step: '{task.description}' "
                        f"(similar to '{existing.description}')"
                    )
                    break
            
            if not is_redundant:
                filtered.append(task)
        
        return filtered


@dataclass
class SubTask:
    """
    サブタスク
    
    Attributes
    ----------
    id : str
        タスクID
    description : str
        説明
    mini_candidate : Optional[str]
        推奨Mini
    pattern_candidate : Optional[str]
        推奨パターンハッシュ
    priority : int
        優先度（高いほど優先）
    dependencies : List[str]
        依存するタスクIDのリスト
    """
    id: str
    description: str
    mini_candidate: Optional[str] = None
    pattern_candidate: Optional[str] = None
    priority: int = 5
    dependencies: List[str] = None
    
    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = []


class Plan(BaseModel):
    """
    実行プラン（Pydanticモデル）
    
    ZeroTokenRouter が使う統一インターフェース
    """
    task_type: str
    steps: List[PlanStep]
    thought: Optional[str] = None
    confidence: float = 0.8
    
    def steps_in_order(self) -> List[PlanStep]:
        """
        依存関係を解決した順番でステップを返す
        
        Returns
        -------
        List[PlanStep]
            順序付けられたステップのリスト
        """
        ordered = []
        remaining = self.steps.copy()
        completed_ids = set()
        
        while remaining:
            # 依存関係が解決されたステップを探す
            ready = [
                step for step in remaining
                if all(dep_id in completed_ids for dep_id in step.dependencies)
            ]
            
            if not ready:
                # 循環依存の可能性がある場合は優先度でソート
                ready = sorted(remaining, key=lambda s: s.priority, reverse=True)
                ready = [ready[0]] if ready else []
            
            # 優先度でソート
            ready.sort(key=lambda s: s.priority, reverse=True)
            
            for step in ready:
                ordered.append(step)
                completed_ids.add(step.id)
                remaining.remove(step)
        
        return ordered


@dataclass
class ExecutionPlan:
    """
    実行プラン
    
    Attributes
    ----------
    thought : Thought
        思考
    sub_tasks : List[SubTask]
        サブタスクのリスト
    estimated_steps : int
        推定ステップ数
    confidence : float
        プランの信頼度
    """
    thought: Thought
    sub_tasks: List[SubTask]
    estimated_steps: int
    confidence: float = 0.8


class ReActPlanner:
    """
    ReAct + Symbolic Planning プランナー
    
    Commander が思考を出してから実行プランを立てる
    """
    
    def __init__(
        self,
        use_pattern_registry: bool = True,
        use_strategy_map: bool = True,
    ):
        """
        Parameters
        ----------
        use_pattern_registry : bool
            Pattern Registry を使用するか
        use_strategy_map : bool
            Strategy Map を使用するか
        """
        self.use_pattern_registry = use_pattern_registry
        self.use_strategy_map = use_strategy_map
        
        # HSA Memory の初期化（planning hints用）
        self._hsa_memory = None
        try:
            from .hsa_memory import HSAMemory
            self._hsa_memory = HSAMemory()
            logger.info("[ReActPlanner] HSA Memory enabled")
        except ImportError:
            logger.warning("[ReActPlanner] HSA Memory not available")
    
    def plan(
        self,
        task_type: str,
        target: Optional[str],
        metadata: Dict[str, Any],
        available_minis: List[str],
        patterns: List[Dict[str, Any]],
        strategy_map: Optional[Any] = None,
    ) -> Plan:
        """
        実行プランを立てる
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : Optional[str]
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        available_minis : List[str]
            利用可能なMiniのリスト
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        strategy_map : Optional[Any]
            Strategy Map インスタンス
        
        Returns
        -------
        ExecutionPlan
            実行プラン
        """
        # Step 0: HSA Memory から planning hints を取得
        planning_hints = {}
        if self._hsa_memory:
            try:
                task_summary = self._hsa_memory.get_task_summary(task_type)
                planning_hints = {
                    "typical_steps": task_summary.get("typical_steps", []),
                    "top_minis": task_summary.get("top_minis", []),
                    "bad_patterns": task_summary.get("bad_patterns", []),
                    "success_rate": task_summary.get("success_rate", 0.0),
                }
                logger.info(
                    f"[ReActPlanner] Retrieved planning hints from HSA: "
                    f"typical_steps={len(planning_hints['typical_steps'])}, "
                    f"success_rate={planning_hints['success_rate']:.2f}"
                )
            except Exception as e:
                logger.warning(f"[ReActPlanner] Failed to get planning hints from HSA: {e}")
        
        # Step 1: ReAct 風に思考を出す（planning hints を参照）
        thought = self._generate_thought(task_type, target, metadata, patterns, planning_hints)
        
        # Step 2: サブタスクを生成（planning hints を参照）
        sub_tasks = self._generate_subtasks(
            thought, task_type, target, metadata, patterns, strategy_map, planning_hints
        )
        
        # Step 2: サブタスクをMini/Patternにマッピング
        mapped_sub_tasks = self._map_to_minis_and_patterns(
            sub_tasks, available_minis, patterns
        )
        
        # Step 3: 過剰分解を検出・統合
        optimized_sub_tasks = self._optimize_subtasks(mapped_sub_tasks, task_type, patterns)
        
        # Step 4: 依存関係を解決して順序付け
        ordered_sub_tasks = self._resolve_dependencies(optimized_sub_tasks)
        
        # PlanStep に変換
        plan_steps = []
        for sub_task in ordered_sub_tasks:
            plan_step = PlanStep(
                id=sub_task.id,
                subtask=sub_task.description,
                candidates=[sub_task.mini_candidate] if sub_task.mini_candidate else [],
                dependencies=sub_task.dependencies,
                mini_candidate=sub_task.mini_candidate,
                pattern_candidate=sub_task.pattern_candidate,
                priority=sub_task.priority,
            )
            plan_steps.append(plan_step)
        
        # プランの信頼度を計算
        confidence = self._calculate_plan_confidence(
            thought, ordered_sub_tasks, patterns
        )
        
        return Plan(
            task_type=task_type,
            steps=plan_steps,
            thought=thought.content,
            confidence=confidence,
        )
    
    def _generate_thought(
        self,
        task_type: str,
        target: Optional[str],
        metadata: Dict[str, Any],
        patterns: List[Dict[str, Any]],
        planning_hints: Optional[Dict[str, Any]] = None,
    ) -> Thought:
        """
        思考を生成（ReAct スタイル）
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : Optional[str]
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        Thought
            思考
        """
        # 過去のパターンを参照
        relevant_patterns = [
            p for p in patterns
            if self._is_pattern_relevant(p, task_type, metadata)
        ]
        
        # HSA の planning hints を参照
        if planning_hints and planning_hints.get("typical_steps"):
            # HSA から典型的なステップ列を取得
            typical_steps = planning_hints["typical_steps"]
            success_rate = planning_hints.get("success_rate", 0.0)
            
            content = (
                f"Task: {task_type}. "
                f"Found typical steps from HSA: {' → '.join(typical_steps)}. "
                f"Historical success rate: {success_rate:.1%}. "
                f"Will follow this proven approach."
            )
            reasoning = (
                f"HSA Memory indicates this task type has {success_rate:.1%} success rate "
                f"with typical steps: {' → '.join(typical_steps)}. "
                f"Using HSA insights for planning."
            )
            confidence = min(0.9, 0.6 + success_rate * 0.3)  # 成功率に基づいて信頼度を調整
        elif relevant_patterns:
            # 過去の成功パターンがある場合
            best_pattern = max(
                relevant_patterns,
                key=lambda p: p.get("success_rate", 0.0) * p.get("avg_confidence", 0.0)
            )
            pattern_seq = best_pattern.get("step_sequence", [])
            
            content = (
                f"Task: {task_type}. "
                f"Found successful pattern: {' → '.join(pattern_seq)}. "
                f"Will follow similar approach."
            )
            reasoning = (
                f"Pattern {best_pattern.get('pattern_hash', 'unknown')[:16]} "
                f"has success rate {best_pattern.get('success_rate', 0.0):.1%} "
                f"and confidence {best_pattern.get('avg_confidence', 0.0):.2f}. "
                f"Using this as reference."
            )
            confidence = best_pattern.get("avg_confidence", 0.8)
        else:
            # パターンがない場合は標準的な思考
            content = (
                f"Task: {task_type}. "
                f"No previous pattern found. "
                f"Will use standard approach: clarify → check → generate → verify."
            )
            reasoning = "No historical pattern available, using default workflow."
            confidence = 0.6
        
        return Thought(
            content=content,
            reasoning=reasoning,
            confidence=confidence,
        )
    
    def _is_pattern_relevant(
        self,
        pattern: Dict[str, Any],
        task_type: str,
        metadata: Dict[str, Any],
    ) -> bool:
        """
        パターンが関連しているかチェック
        
        Parameters
        ----------
        pattern : Dict[str, Any]
            パターン情報
        task_type : str
            タスクタイプ
        metadata : Dict[str, Any]
            メタデータ
        
        Returns
        -------
        bool
            関連しているかどうか
        """
        pattern_metadata = pattern.get("metadata", {})
        pattern_task_types = pattern_metadata.get("task_types", [])
        
        # タスクタイプが一致
        if task_type in pattern_task_types or "*" in pattern_task_types:
            return True
        
        return False
    
    def _generate_subtasks(
        self,
        thought: Thought,
        task_type: str,
        target: Optional[str],
        metadata: Dict[str, Any],
        patterns: List[Dict[str, Any]],
        strategy_map: Optional[Any],
        planning_hints: Optional[Dict[str, Any]] = None,
    ) -> List[SubTask]:
        """
        サブタスクを生成
        
        Parameters
        ----------
        thought : Thought
            思考
        task_type : str
            タスクタイプ
        target : Optional[str]
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        strategy_map : Optional[Any]
            Strategy Map インスタンス
        
        Returns
        -------
        List[SubTask]
            サブタスクのリスト
        """
        sub_tasks = []
        
        # HSA の planning hints を参照してサブタスクを生成
        if planning_hints and planning_hints.get("typical_steps"):
            # 典型的なステップ列からサブタスクを生成
            typical_steps = planning_hints["typical_steps"]
            top_minis = planning_hints.get("top_minis", [])
            
            for i, step_name in enumerate(typical_steps):
                # step_name から Mini を推測
                mini_candidate = None
                if top_minis and i < len(top_minis):
                    mini_candidate = top_minis[i]
                else:
                    # デフォルトの推測
                    step_lower = step_name.lower()
                    if "clarify" in step_lower:
                        mini_candidate = "clarify"
                    elif "generate" in step_lower or "code" in step_lower:
                        mini_candidate = "generate"
                    elif "check" in step_lower or "verify" in step_lower:
                        mini_candidate = "check"
                    elif "fix" in step_lower:
                        mini_candidate = "fix"
                
                sub_task = SubTask(
                    id=f"hsa_step_{i}",
                    description=f"{step_name} (from HSA typical pattern)",
                    mini_candidate=mini_candidate,
                    priority=10 - i,  # 最初のステップほど優先度が高い
                    dependencies=[f"hsa_step_{i-1}"] if i > 0 else [],
                )
                sub_tasks.append(sub_task)
            
            logger.info(f"[ReActPlanner] Generated {len(sub_tasks)} subtasks from HSA typical steps")
        
        # HSA のヒントがない、または標準的なタスクタイプの場合は従来のロジック
        if not sub_tasks:
            # タスクタイプに応じた標準的なサブタスクを生成
            if task_type == "create_mini":
                sub_tasks = [
                    SubTask(
                        id="clarify_requirements",
                        description="Clarify mini requirements and specifications",
                        mini_candidate="clarify",
                        priority=10,
                    ),
                    SubTask(
                        id="generate_code",
                        description="Generate mini code",
                        mini_candidate="generate",
                        priority=8,
                        dependencies=["clarify_requirements"],
                    ),
                    SubTask(
                        id="verify_code",
                        description="Verify generated code",
                        mini_candidate="check",
                        priority=6,
                        dependencies=["generate_code"],
                    ),
                ]
            elif task_type == "fix_error":
                sub_tasks = [
                    SubTask(
                        id="identify_error",
                        description="Identify the error",
                        mini_candidate="check",
                        priority=10,
                    ),
                    SubTask(
                        id="fix_error",
                        description="Fix the error",
                        mini_candidate="fix",
                        priority=8,
                        dependencies=["identify_error"],
                    ),
                    SubTask(
                        id="verify_fix",
                        description="Verify the fix",
                        mini_candidate="check",
                        priority=6,
                        dependencies=["fix_error"],
                    ),
                ]
            else:
                # デフォルト：標準的なワークフロー
                sub_tasks = [
                    SubTask(
                        id="clarify",
                        description="Clarify task requirements",
                        mini_candidate="clarify",
                        priority=10,
                    ),
                    SubTask(
                        id="execute",
                        description="Execute the task",
                        mini_candidate="generate",
                        priority=8,
                        dependencies=["clarify"],
                    ),
                    SubTask(
                        id="verify",
                        description="Verify the result",
                        mini_candidate="check",
                        priority=6,
                        dependencies=["execute"],
                    ),
                ]
            
        # Strategy Map から最適ルートを参照
        if strategy_map and self.use_strategy_map:
            try:
                # Strategy Map から最適ルートを取得（簡易版）
                # 実際の実装では strategy_map.get_optimal_route() などを呼ぶ
                pass
            except Exception as e:
                logger.warning(f"[ReActPlanner] Strategy Map access failed: {e}")
        
        return sub_tasks
    
    def _map_to_minis_and_patterns(
        self,
        sub_tasks: List[SubTask],
        available_minis: List[str],
        patterns: List[Dict[str, Any]],
    ) -> List[SubTask]:
        """
        サブタスクをMini/Patternにマッピング
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        available_minis : List[str]
            利用可能なMiniのリスト
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        List[SubTask]
            マッピング済みサブタスクのリスト
        """
        mapped = []
        
        for sub_task in sub_tasks:
            # Mini候補を検証
            if sub_task.mini_candidate and sub_task.mini_candidate.lower() not in [m.lower() for m in available_minis]:
                # 利用可能なMiniに置き換え
                sub_task.mini_candidate = self._find_alternative_mini(
                    sub_task.mini_candidate, available_minis
                )
            
            # パターン候補を検索
            if patterns:
                pattern_candidate = self._find_matching_pattern(
                    sub_task, patterns
                )
                if pattern_candidate:
                    sub_task.pattern_candidate = pattern_candidate
        
            mapped.append(sub_task)
        
        return mapped
    
    def _find_alternative_mini(
        self,
        preferred_mini: str,
        available_minis: List[str],
    ) -> Optional[str]:
        """
        代替Miniを検索
        
        Parameters
        ----------
        preferred_mini : str
            希望するMini
        available_minis : List[str]
            利用可能なMiniのリスト
        
        Returns
        -------
        Optional[str]
            代替Mini（見つからない場合はNone）
        """
        # 簡易版：最初の利用可能なMiniを返す
        if available_minis:
            return available_minis[0]
        return None
    
    def _find_matching_pattern(
        self,
        sub_task: SubTask,
        patterns: List[Dict[str, Any]],
    ) -> Optional[str]:
        """
        マッチするパターンを検索
        
        Parameters
        ----------
        sub_task : SubTask
            サブタスク
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        Optional[str]
            パターンハッシュ（見つからない場合はNone）
        """
        # サブタスクのMini候補がパターンに含まれているかチェック
        for pattern in patterns:
            step_sequence = pattern.get("step_sequence", [])
            if sub_task.mini_candidate and sub_task.mini_candidate.lower() in [s.lower() for s in step_sequence]:
                return pattern.get("pattern_hash")
        
        return None
    
    def _resolve_dependencies(
        self,
        sub_tasks: List[SubTask],
    ) -> List[SubTask]:
        """
        依存関係を解決して順序付け
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        
        Returns
        -------
        List[SubTask]
            順序付けられたサブタスクのリスト
        """
        # トポロジカルソート（簡易版）
        ordered = []
        remaining = sub_tasks.copy()
        completed_ids = set()
        
        while remaining:
            # 依存関係が解決されたタスクを探す
            ready = [
                task for task in remaining
                if all(dep_id in completed_ids for dep_id in task.dependencies)
            ]
            
            if not ready:
                # 循環依存の可能性がある場合は優先度でソート
                ready = sorted(remaining, key=lambda t: t.priority, reverse=True)
                ready = [ready[0]] if ready else []
            
            # 優先度でソート
            ready.sort(key=lambda t: t.priority, reverse=True)
            
            for task in ready:
                ordered.append(task)
                completed_ids.add(task.id)
                remaining.remove(task)
        
        return ordered
    
    def _estimate_steps(self, sub_tasks: List[SubTask]) -> int:
        """
        推定ステップ数を計算
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        
        Returns
        -------
        int
            推定ステップ数
        """
        # 各サブタスクが1ステップと仮定（簡易版）
        return len(sub_tasks)
    
    def _calculate_plan_confidence(
        self,
        thought: Thought,
        sub_tasks: List[SubTask],
        patterns: List[Dict[str, Any]],
    ) -> float:
        """
        プランの信頼度を計算
        
        Parameters
        ----------
        thought : Thought
            思考
        sub_tasks : List[SubTask]
            サブタスクのリスト
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        float
            信頼度（0.0-1.0）
        """
        # 思考の信頼度
        thought_confidence = thought.confidence
        
        # パターンマッチ率
        pattern_match_count = sum(
            1 for task in sub_tasks if task.pattern_candidate
        )
        pattern_match_rate = pattern_match_count / len(sub_tasks) if sub_tasks else 0.0
        
        # 統合信頼度
        confidence = thought_confidence * 0.6 + pattern_match_rate * 0.4
        
        return min(1.0, max(0.0, confidence))
    
    def _detect_over_decomposition(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
        patterns: List[Dict[str, Any]],
    ) -> bool:
        """
        過剰分解を検出
        
        平均 + 2σ を超えたら過剰分解と見なす
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        bool
            過剰分解の場合 True
        """
        current_step_count = len(sub_tasks)
        
        # 過去のパターンから平均ステップ数を取得
        relevant_patterns = [
            p for p in patterns
            if self._is_pattern_relevant(p, task_type, {})
        ]
        
        if not relevant_patterns:
            # パターンがない場合は、タスクタイプに応じた標準的なステップ数と比較
            standard_steps = {
                "create_mini": 3,
                "fix_error": 3,
                "env_and_port_check": 4,
                "github_repo_setup": 3,
                "default": 3,
            }
            expected_steps = standard_steps.get(task_type, standard_steps["default"])
            # 標準の2倍以上なら過剰分解
            return current_step_count > expected_steps * 2
        
        # 過去のパターンから平均と標準偏差を計算
        pattern_step_counts = []
        for pattern in relevant_patterns:
            step_seq = pattern.get("step_sequence", [])
            if step_seq:
                pattern_step_counts.append(len(step_seq))
        
        if not pattern_step_counts:
            return False
        
        # 平均と標準偏差を計算
        import statistics
        avg_steps = statistics.mean(pattern_step_counts)
        if len(pattern_step_counts) > 1:
            std_steps = statistics.stdev(pattern_step_counts)
        else:
            std_steps = 0.0
        
        # 平均 + 2σ を超えたら過剰分解
        threshold = avg_steps + 2 * std_steps
        is_over_decomposed = current_step_count > threshold
        
        if is_over_decomposed:
            logger.warning(
                f"[ReActPlanner] Over-decomposition detected: "
                f"{current_step_count} steps (threshold: {threshold:.1f}, avg: {avg_steps:.1f})"
            )
        
        return is_over_decomposed
    
    def _optimize_subtasks(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
        patterns: List[Dict[str, Any]],
    ) -> List[SubTask]:
        """
        サブタスクを最適化（過剰分解の統合・不要ステップのスキップ）
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        patterns : List[Dict[str, Any]]
            Good Pattern のリスト
        
        Returns
        -------
        List[SubTask]
            最適化されたサブタスクのリスト
        """
        # 過剰分解を検出
        if not self._detect_over_decomposition(sub_tasks, task_type, patterns):
            return sub_tasks
        
        logger.info(f"[ReActPlanner] Optimizing {len(sub_tasks)} subtasks")
        
        # 統合可能なステップを検出
        merged = self._merge_similar_steps(sub_tasks, task_type)
        
        # スキップ可能なステップを検出
        filtered = self._skip_redundant_steps(merged, task_type)
        
        return filtered
    
    def _merge_similar_steps(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
    ) -> List[SubTask]:
        """
        類似ステップを統合
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        
        Returns
        -------
        List[SubTask]
            統合されたサブタスクのリスト
        """
        # 統合ルール
        merge_rules = {
            "env_and_port_check": [
                # envチェックとportチェックを統合
                {
                    "keywords": ["env", "environment"],
                    "merge_with": ["port", "port_check"],
                    "merged_description": "Check environment and port availability",
                    "merged_mini": "check",
                },
            ],
            "github_repo_setup": [
                # リポ作成とpushを統合（可能な場合）
                {
                    "keywords": ["create", "repo"],
                    "merge_with": ["push", "commit"],
                    "merged_description": "Create repository and push initial commit",
                    "merged_mini": "git",
                },
            ],
        }
        
        rules = merge_rules.get(task_type, [])
        if not rules:
            return sub_tasks
        
        merged = []
        i = 0
        while i < len(sub_tasks):
            task = sub_tasks[i]
            merged_task = task
            
            # 統合ルールをチェック
            for rule in rules:
                keywords = rule.get("keywords", [])
                merge_with = rule.get("merge_with", [])
                
                # 現在のタスクがキーワードにマッチするか
                task_desc_lower = task.description.lower()
                if any(kw in task_desc_lower for kw in keywords):
                    # 次のタスクが統合対象かチェック
                    if i + 1 < len(sub_tasks):
                        next_task = sub_tasks[i + 1]
                        next_desc_lower = next_task.description.lower()
                        if any(mw in next_desc_lower for mw in merge_with):
                            # 統合
                            merged_task = SubTask(
                                id=f"{task.id}_merged",
                                description=rule.get("merged_description", task.description),
                                mini_candidate=rule.get("merged_mini", task.mini_candidate),
                                priority=max(task.priority, next_task.priority),
                                dependencies=task.dependencies,
                            )
                            i += 1  # 次のタスクをスキップ
                            logger.info(
                                f"[ReActPlanner] Merged steps: '{task.description}' + '{next_task.description}'"
                            )
                            break
            
            merged.append(merged_task)
            i += 1
        
        return merged
    
    def _skip_redundant_steps(
        self,
        sub_tasks: List[SubTask],
        task_type: str,
    ) -> List[SubTask]:
        """
        冗長なステップをスキップ
        
        Parameters
        ----------
        sub_tasks : List[SubTask]
            サブタスクのリスト
        task_type : str
            タスクタイプ
        
        Returns
        -------
        List[SubTask]
            スキップ後のサブタスクのリスト
        """
        # スキップルール（簡易版）
        # 実際の実装では、過去の実行履歴から「すでに成功しているチェック」を判定
        
        filtered = []
        for task in sub_tasks:
            # 重複チェックをスキップ（簡易版）
            task_desc_lower = task.description.lower()
            
            # 同じような説明のタスクが既にある場合はスキップ
            is_redundant = False
            for existing in filtered:
                existing_desc_lower = existing.description.lower()
                # 類似度チェック（簡易版：キーワードの重複）
                task_words = set(task_desc_lower.split())
                existing_words = set(existing_desc_lower.split())
                common_words = task_words & existing_words
                
                if len(common_words) >= 2 and len(task_words) <= 5:
                    # 2つ以上の共通キーワードがあり、短い説明の場合は冗長と見なす
                    is_redundant = True
                    logger.info(
                        f"[ReActPlanner] Skipping redundant step: '{task.description}' "
                        f"(similar to '{existing.description}')"
                    )
                    break
            
            if not is_redundant:
                filtered.append(task)
        
        return filtered
