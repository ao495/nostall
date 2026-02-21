"""
commander_wave2.py
Commander Wave 2 - 第2波統合 Commander

HSA + ZeroToken v2 + GFlowNet/ToT を統合した Commander
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger("commander_wave2")


class CommanderWave2:
    """
    第2波統合 Commander
    
    HSA + ZeroToken v2 + GFlowNet/ToT を統合
    """
    
    def __init__(
        self,
        base_commander: Optional[Any] = None,
        enable_hsa: bool = True,
        enable_zero_token_v2: bool = True,
        enable_gflownet: bool = True,
    ):
        """
        Parameters
        ----------
        base_commander : Optional[Any]
            ベースとなる Commander（既存の Commander）
        enable_hsa : bool
            HSA を有効化するか
        enable_zero_token_v2 : bool
            ZeroToken v2 を有効化するか
        enable_gflownet : bool
            GFlowNet/ToT を有効化するか
        """
        self.base_commander = base_commander
        
        # HSA Memory の初期化
        self.hsa_memory = None
        if enable_hsa:
            try:
                from .hsa_memory import HSAMemory
                self.hsa_memory = HSAMemory()
                logger.info("[CommanderWave2] HSA Memory enabled")
            except ImportError:
                logger.warning("[CommanderWave2] HSA Memory not available")
        
        # ZeroToken Router v2 の初期化
        self.zero_token_router_v2 = None
        if enable_zero_token_v2:
            try:
                from .zero_token_v2 import ZeroTokenRouterV2
                # ベースルーターを取得（既存の ZeroTokenRouter）
                base_router = None
                if base_commander:
                    base_router = getattr(base_commander, "_zero_token_router", None)
                self.zero_token_router_v2 = ZeroTokenRouterV2(base_router=base_router)
                logger.info("[CommanderWave2] ZeroToken Router v2 enabled")
            except ImportError:
                logger.warning("[CommanderWave2] ZeroToken Router v2 not available")
        
        # GFlowNet Explorer の初期化
        self.gflownet_explorer = None
        if enable_gflownet:
            try:
                from .gflownet_explorer import GFlowNetExplorer
                self.gflownet_explorer = GFlowNetExplorer(num_branches=3)
                logger.info("[CommanderWave2] GFlowNet Explorer enabled")
            except ImportError:
                logger.warning("[CommanderWave2] GFlowNet Explorer not available")
        
        # ReAct Planner の初期化（既存のものを使用）
        self.react_planner = None
        if base_commander:
            self.react_planner = getattr(base_commander, "_react_planner", None)
    
    def execute_with_wave2(
        self,
        request: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        第2波機能を統合した実行
        
        1. HSA から長期記憶を参照
        2. ReActPlanner で計画生成（HSA を参照）
        3. GFlowNet で並列探索
        4. ZeroToken v2 で Latent通信実行
        5. HSA に結果を記憶
        
        Parameters
        ----------
        request : Dict[str, Any]
            リクエスト
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        task_type = request.get("intent", "")
        target = request.get("args", {}).get("name", request.get("args", {}).get("target", ""))
        metadata = request.get("args", {})
        
        # 1. HSA から長期記憶を参照
        planning_context = {}
        if self.hsa_memory:
            planning_context = self.hsa_memory.get_context_for_planning(
                task_type=task_type,
                target=target,
            )
            logger.info(f"[CommanderWave2] Retrieved planning context from HSA: {len(planning_context.get('recent_successful_patterns', []))} patterns")
        
        # 2. ReActPlanner で計画生成（HSA を参照）
        plan = None
        if self.react_planner:
            # 利用可能なMiniを取得
            available_minis = []
            if self.base_commander:
                mini_configs = getattr(self.base_commander, "mini_configs", {})
                available_minis = list(mini_configs.keys())
            
            # Good Pattern を取得
            patterns = []
            if self.hsa_memory:
                # HSA から最近の成功パターンを取得
                recent_patterns = planning_context.get("recent_successful_patterns", [])
                patterns = recent_patterns  # 簡易版
            
            plan = self.react_planner.plan(
                task_type=task_type,
                target=target,
                metadata=metadata,
                available_minis=available_minis,
                patterns=patterns,
                strategy_map=None,
            )
            logger.info(f"[CommanderWave2] Generated plan: {len(plan.steps)} steps")
        
        # 3. GFlowNet で並列探索（オプション）
        best_branch = None
        if self.gflownet_explorer and plan:
            branches = self.gflownet_explorer.explore(
                task_type=task_type,
                target=target,
                metadata=metadata,
                react_planner=self.react_planner,
                available_minis=available_minis if 'available_minis' in locals() else [],
                patterns=patterns if 'patterns' in locals() else [],
            )
            best_branch = self.gflownet_explorer.get_best_branch()
            logger.info(f"[CommanderWave2] Explored {len(branches)} branches, best score: {best_branch.score if best_branch else 0.0:.2f}")
        
        # 4. ZeroToken v2 で Latent通信実行（オプション）
        result = None
        if self.zero_token_router_v2:
            # リクエストをLatent表現にエンコード
            latent_request = self.zero_token_router_v2.encode_request(request)
            logger.info(f"[CommanderWave2] Encoded request: compression_ratio={latent_request.get('compression_ratio', 0.0):.2%}")
            
            # Latent通信でルーティング
            latent_response = self.zero_token_router_v2.route_latent(latent_request)
            
            # レスポンスをデコード
            result = self.zero_token_router_v2.decode_response(latent_response)
        else:
            # フォールバック：通常の実行
            if self.base_commander:
                result = self.base_commander.execute(request)
        
        # 5. HSA に結果を記憶
        if self.hsa_memory and result:
            self.hsa_memory.update({
                "type": "loop_completed",
                "data": {
                    "loop_id": result.get("loop_id", "unknown"),
                    "task_type": task_type,
                    "status": result.get("status", "unknown"),
                    "steps": result.get("steps", []),
                },
            })
            logger.info("[CommanderWave2] Stored result in HSA Memory")
        
        return {
            "result": result,
            "plan": plan.model_dump() if plan and hasattr(plan, "model_dump") else None,
            "best_branch": {
                "branch_id": best_branch.branch_id,
                "score": best_branch.score,
                "status": best_branch.status.value,
            } if best_branch else None,
            "hsa_context": planning_context,
        }




