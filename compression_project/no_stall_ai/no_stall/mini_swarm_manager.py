"""
mini_swarm_manager.py
Mini大量運用マネージャー - アリ構造フル実装

CPU+I/O帯域依存のアーキテクチャを活かした大量Mini運用システム
- Mini10体構成テンプレート
- Mini50体構成（アリ構造フル実装）
- Mini自動生成＋淘汰アルゴリズム
- 負荷管理と最適化
"""

import os
import json
import random
import uuid
import time
import psutil
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import logging

logger = logging.getLogger("mini_swarm")


class MiniSwarmManager:
    """
    Mini大量運用マネージャー
    
    CPU+I/O帯域依存のアーキテクチャを活かして
    大量のMiniを効率的に運用する
    """
    
    # CPUコア数から推奨Mini数を計算
    CPU_CORE_TO_MINI_RATIO = 5  # 1コアあたり5-10体（安全値として5）
    MINI_MIN_POPULATION = 6
    MINI_MAX_POPULATION = 32
    INITIAL_MINI_COUNT_RANGE = (10, 20)
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        初期化
        
        Parameters
        ----------
        base_dir : Path, optional
            Miniディレクトリのベースパス
        """
        if base_dir is None:
            base_dir = Path(__file__).parent / "minis"
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # システムリソース情報
        self.cpu_count = psutil.cpu_count(logical=False)  # 物理コア数
        self.cpu_logical = psutil.cpu_count(logical=True)  # 論理コア数
        self.memory_total = psutil.virtual_memory().total / (1024**3)  # GB
        
        # 推奨Mini数
        self.recommended_mini_count = self.cpu_count * self.CPU_CORE_TO_MINI_RATIO
        
        logger.info(
            f"MiniSwarmManager initialized: "
            f"CPU cores={self.cpu_count}, "
            f"Memory={self.memory_total:.1f}GB, "
            f"Recommended Mini count={self.recommended_mini_count}"
        )
    
    def get_system_capacity(self) -> Dict[str, Any]:
        """
        システムキャパシティを取得
        
        Returns
        -------
        Dict[str, Any]
            システム情報と推奨設定
        """
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        
        return {
            "cpu": {
                "physical_cores": self.cpu_count,
                "logical_cores": self.cpu_logical,
                "usage_percent": cpu_percent,
            },
            "memory": {
                "total_gb": round(self.memory_total, 1),
                "available_gb": round(memory.available / (1024**3), 1),
                "usage_percent": memory.percent,
            },
            "recommendations": {
                "mini_count_safe": self.recommended_mini_count,
                "mini_count_max": self.cpu_logical * 10,  # 論理コア×10が上限
                "memory_per_mini_mb": 30,  # 1体あたり30MB想定
            }
        }
    
    def create_template_10(self) -> List[str]:
        """
        Mini10体構成テンプレートを作成
        
        バランスの取れた構成：
        - Clarify: 4体（異なるスタイル）
        - Commit: 3体（異なるアプローチ）
        - Inspector: 1体
        - Reviewer: 1体
        - Optimizer: 1体
        
        Returns
        -------
        List[str]
            作成されたMini名のリスト
        """
        created = []
        
        # Clarify Mini 4体
        clarify_styles = ["precise", "contextual", "reasoning", "structural"]
        for i, style in enumerate(clarify_styles):
            mini_name = self._create_clarify_mini(
                style=style,
                depth=i % 3,
                suffix=f"template10_{i}"
            )
            created.append(mini_name)
        
        # Commit Mini 3体
        commit_styles = ["fast", "precise", "creative"]
        for i, style in enumerate(commit_styles):
            mini_name = self._create_commit_mini(
                style=style,
                suffix=f"template10_{i}"
            )
            created.append(mini_name)
        
        # Inspector 1体
        mini_name = self._create_inspector_mini(suffix="template10")
        created.append(mini_name)
        
        # Reviewer 1体
        mini_name = self._create_reviewer_mini(suffix="template10")
        created.append(mini_name)
        
        # Optimizer 1体
        mini_name = self._create_optimizer_mini(suffix="template10")
        created.append(mini_name)
        
        logger.info(f"Created template_10: {len(created)} minis")
        return created
    
    def create_swarm_50(self) -> List[str]:
        """
        Mini50体構成（アリ構造フル実装）を作成
        
        アリのコロニー構造を模倣：
        - Worker (Clarify): 30体（多様なスタイル）
        - Builder (Commit): 10体（異なるアプローチ）
        - Scout (Inspector): 5体（探索・検証）
        - Queen (Reviewer): 3体（統合・判断）
        - Optimizer: 2体（最適化）
        
        Returns
        -------
        List[str]
            作成されたMini名のリスト
        """
        created = []
        
        # Worker (Clarify) 30体
        clarify_configs = [
            ("precise", 0), ("precise", 1), ("precise", 3),
            ("contextual", 0), ("contextual", 1), ("contextual", 3),
            ("reasoning", 0), ("reasoning", 1), ("reasoning", 3),
            ("structural", 0), ("structural", 1), ("structural", 3),
            ("aggressive", 0), ("aggressive", 1),
            ("friendly", 0), ("friendly", 1),
            ("fast", 0), ("fast", 1),
            # ランダムバリエーション 12体
        ]
        
        for i in range(30):
            if i < len(clarify_configs):
                style, depth = clarify_configs[i]
            else:
                style = random.choice(["precise", "contextual", "reasoning", "structural"])
                depth = random.choice([0, 1, 3])
            
            mini_name = self._create_clarify_mini(
                style=style,
                depth=depth,
                suffix=f"swarm50_worker_{i}"
            )
            created.append(mini_name)
        
        # Builder (Commit) 10体
        commit_styles = ["fast", "precise", "creative"] * 3 + ["fast"]
        for i, style in enumerate(commit_styles[:10]):
            mini_name = self._create_commit_mini(
                style=style,
                suffix=f"swarm50_builder_{i}"
            )
            created.append(mini_name)
        
        # Scout (Inspector) 5体
        for i in range(5):
            mini_name = self._create_inspector_mini(
                suffix=f"swarm50_scout_{i}"
            )
            created.append(mini_name)
        
        # Queen (Reviewer) 3体
        for i in range(3):
            mini_name = self._create_reviewer_mini(
                suffix=f"swarm50_queen_{i}"
            )
            created.append(mini_name)
        
        # Optimizer 2体
        for i in range(2):
            mini_name = self._create_optimizer_mini(
                suffix=f"swarm50_optimizer_{i}"
            )
            created.append(mini_name)
        
        logger.info(f"Created swarm_50: {len(created)} minis")
        return created
    
    def create_swarm_custom(
        self,
        clarify_count: int = 0,
        commit_count: int = 0,
        inspector_count: int = 0,
        reviewer_count: int = 0,
        optimizer_count: int = 0,
    ) -> List[str]:
        """
        カスタム構成を作成
        
        Parameters
        ----------
        clarify_count : int
            Clarify Mini数
        commit_count : int
            Commit Mini数
        inspector_count : int
            Inspector Mini数
        reviewer_count : int
            Reviewer Mini数
        optimizer_count : int
            Optimizer Mini数
        
        Returns
        -------
        List[str]
            作成されたMini名のリスト
        """
        created = []
        
        # Clarify
        for i in range(clarify_count):
            style = random.choice(["precise", "contextual", "reasoning", "structural", "aggressive", "friendly"])
            depth = random.choice([0, 1, 3])
            mini_name = self._create_clarify_mini(
                style=style,
                depth=depth,
                suffix=f"custom_clarify_{i}"
            )
            created.append(mini_name)
        
        # Commit
        for i in range(commit_count):
            style = random.choice(["fast", "precise", "creative"])
            mini_name = self._create_commit_mini(
                style=style,
                suffix=f"custom_commit_{i}"
            )
            created.append(mini_name)
        
        # Inspector
        for i in range(inspector_count):
            mini_name = self._create_inspector_mini(
                suffix=f"custom_inspector_{i}"
            )
            created.append(mini_name)
        
        # Reviewer
        for i in range(reviewer_count):
            mini_name = self._create_reviewer_mini(
                suffix=f"custom_reviewer_{i}"
            )
            created.append(mini_name)
        
        # Optimizer
        for i in range(optimizer_count):
            mini_name = self._create_optimizer_mini(
                suffix=f"custom_optimizer_{i}"
            )
            created.append(mini_name)
        
        logger.info(f"Created custom swarm: {len(created)} minis")
        return created
    
    def create_optimized_swarm(self, target_count: Optional[int] = None) -> Dict[str, Any]:
        """
        PCスペックに基づいて最適化されたMini構成を自動生成
        
        Parameters
        ----------
        target_count : int, optional
            目標Mini数。Noneの場合はシステムキャパシティから自動計算
        
        Returns
        -------
        Dict[str, Any]
            生成結果と最適化情報
        """
        capacity = self.get_system_capacity()
        
        # 目標Mini数を決定
        if target_count is None:
            # システムキャパシティから最適値を計算
            safe_count = capacity["recommendations"]["mini_count_safe"]
            max_count = capacity["recommendations"]["mini_count_max"]
            
            # メモリ制約を考慮
            available_memory_gb = capacity["memory"]["available_gb"]
            memory_based_max = int(available_memory_gb * 1024 / capacity["recommendations"]["memory_per_mini_mb"])
            
            # CPUとメモリの両方を考慮した最適値
            target_count = min(safe_count, memory_based_max)
            
            # 現在のCPU使用率を考慮して調整
            cpu_usage = capacity["cpu"]["usage_percent"]
            if cpu_usage > 50:
                target_count = int(target_count * 0.8)  # 既に負荷が高い場合は控えめに
            elif cpu_usage < 20:
                target_count = int(target_count * 1.2)  # 余裕がある場合は少し多めに
            
            lower, upper = self.INITIAL_MINI_COUNT_RANGE
            target_count = max(lower, min(target_count, max_count, upper))
        else:
            target_count = max(self.MINI_MIN_POPULATION, min(int(target_count), self.MINI_MAX_POPULATION))
        
        # 最適な構成比率を計算
        # アリ構造に基づく推奨比率:
        # - Worker (Clarify): 60%
        # - Builder (Commit): 20%
        # - Scout (Inspector): 10%
        # - Queen (Reviewer): 6%
        # - Optimizer: 4%
        
        clarify_count = max(1, int(target_count * 0.60))
        commit_count = max(1, int(target_count * 0.20))
        inspector_count = max(1, int(target_count * 0.10))
        reviewer_count = max(1, int(target_count * 0.06))
        optimizer_count = max(1, int(target_count * 0.04))
        
        # 合計が目標数になるように調整
        total = clarify_count + commit_count + inspector_count + reviewer_count + optimizer_count
        if total < target_count:
            # 不足分をClarifyに追加（最も重要）
            clarify_count += (target_count - total)
        elif total > target_count:
            # 超過分をClarifyから削減
            clarify_count = max(1, clarify_count - (total - target_count))
        
        logger.info(
            f"Creating optimized swarm: "
            f"target={target_count}, "
            f"clarify={clarify_count}, "
            f"commit={commit_count}, "
            f"inspector={inspector_count}, "
            f"reviewer={reviewer_count}, "
            f"optimizer={optimizer_count}"
        )
        
        # Miniを生成
        created = self.create_swarm_custom(
            clarify_count=clarify_count,
            commit_count=commit_count,
            inspector_count=inspector_count,
            reviewer_count=reviewer_count,
            optimizer_count=optimizer_count,
        )
        
        return {
            "created_minis": created,
            "count": len(created),
            "target_count": target_count,
            "composition": {
                "clarify": clarify_count,
                "commit": commit_count,
                "inspector": inspector_count,
                "reviewer": reviewer_count,
                "optimizer": optimizer_count,
            },
            "system_info": {
                "cpu_cores": capacity["cpu"]["physical_cores"],
                "cpu_logical": capacity["cpu"]["logical_cores"],
                "memory_gb": capacity["memory"]["total_gb"],
                "available_memory_gb": capacity["memory"]["available_gb"],
                "cpu_usage": capacity["cpu"]["usage_percent"],
                "memory_usage": capacity["memory"]["usage_percent"],
            },
            "recommendations": capacity["recommendations"],
        }
    
    def get_optimization_recommendation(self) -> Dict[str, Any]:
        """
        PCスペックに基づく最適化推奨を取得
        
        Returns
        -------
        Dict[str, Any]
            最適化推奨情報
        """
        capacity = self.get_system_capacity()
        
        # 最適なMini数を計算
        safe_count = capacity["recommendations"]["mini_count_safe"]
        max_count = capacity["recommendations"]["mini_count_max"]
        
        # メモリ制約を考慮
        available_memory_gb = capacity["memory"]["available_gb"]
        memory_based_max = int(available_memory_gb * 1024 / capacity["recommendations"]["memory_per_mini_mb"])
        
        # CPUとメモリの両方を考慮
        optimal_count = min(safe_count, memory_based_max)
        
        # 現在の負荷を考慮
        cpu_usage = capacity["cpu"]["usage_percent"]
        memory_usage = capacity["memory"]["usage_percent"]
        
        # 負荷に応じた推奨
        if cpu_usage > 70 or memory_usage > 80:
            recommendation = "reduce"  # 削減推奨
            recommended_count = int(optimal_count * 0.7)
        elif cpu_usage < 30 and memory_usage < 50:
            recommendation = "increase"  # 増加推奨
            recommended_count = int(optimal_count * 1.3)
        else:
            recommendation = "maintain"  # 維持推奨
            recommended_count = optimal_count
        
        recommended_count = max(10, min(recommended_count, max_count))
        
        # 構成比率を計算
        clarify_count = max(1, int(recommended_count * 0.60))
        commit_count = max(1, int(recommended_count * 0.20))
        inspector_count = max(1, int(recommended_count * 0.10))
        reviewer_count = max(1, int(recommended_count * 0.06))
        optimizer_count = max(1, int(recommended_count * 0.04))
        
        return {
            "recommendation": recommendation,
            "optimal_count": optimal_count,
            "recommended_count": recommended_count,
            "safe_count": safe_count,
            "max_count": max_count,
            "memory_based_max": memory_based_max,
            "composition": {
                "clarify": clarify_count,
                "commit": commit_count,
                "inspector": inspector_count,
                "reviewer": reviewer_count,
                "optimizer": optimizer_count,
            },
            "system_info": {
                "cpu_cores": capacity["cpu"]["physical_cores"],
                "cpu_logical": capacity["cpu"]["logical_cores"],
                "memory_gb": capacity["memory"]["total_gb"],
                "available_memory_gb": capacity["memory"]["available_gb"],
                "cpu_usage": capacity["cpu"]["usage_percent"],
                "memory_usage": capacity["memory"]["usage_percent"],
            },
            "reasoning": {
                "cpu_based": f"CPU物理コア数({capacity['cpu']['physical_cores']}) × 5 = {safe_count}体",
                "memory_based": f"利用可能メモリ({available_memory_gb:.1f}GB) ÷ 30MB = {memory_based_max}体",
                "current_load": f"CPU使用率: {cpu_usage:.1f}%, メモリ使用率: {memory_usage:.1f}%",
            }
        }
    
    def _create_clarify_mini(
        self,
        style: str,
        depth: int,
        suffix: str = None,
        role: str = "explorer",
    ) -> str:
        """Clarify Miniを作成"""
        mini_id = f"mini_clarify_{style}_{depth}_{uuid.uuid4().hex[:8]}"
        mini_name = f"{mini_id}_{suffix}" if suffix else mini_id
        
        mini_dir = self.base_dir / mini_name
        mini_dir.mkdir(parents=True, exist_ok=True)
        
        system_prompts = {
            "precise": "正確性を重視し、曖昧さを排除するClarifyアシスタント。",
            "contextual": "文脈を深く理解し、抜け漏れを確実に拾うClarifyアシスタント。",
            "reasoning": "論理的な推論を重視し、前提条件や因果関係を明確にするClarifyアシスタント。",
            "structural": "全体の構造化を担当し、多視点化・構造化・衝突検知を行うClarifyアシスタント。",
            "aggressive": "積極的に質問し、不明点を徹底的に洗い出すClarifyアシスタント。",
            "friendly": "親しみやすい口調で、ユーザーが答えやすい質問をするClarifyアシスタント。",
            "fast": "迅速に要点を把握し、効率的に質問するClarifyアシスタント。",
        }
        
        profile = {
            "mini_type": "clarify",
            "role": "clarify",
            "specialization_role": role,
            "depth": depth,
            "system_prompt": system_prompts.get(style, system_prompts["precise"]),
            "style": style,
            "tags": ["clarify", style, f"depth{depth}", "swarm"],
            "parameters": {
                "temperature": 0.3 + depth * 0.1,
                "max_tokens": 512 + depth * 256
            },
            "mini_id": mini_id,
            "module": "no_stall_ai.no_stall.mini_services.mini_clarify_001:app"
        }
        
        profile_path = mini_dir / "profile.json"
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)
        
        return mini_name
    
    def _create_commit_mini(self, style: str, suffix: str = None) -> str:
        """Commit Miniを作成"""
        mini_id = f"mini_commit_{style}_{uuid.uuid4().hex[:8]}"
        mini_name = f"{mini_id}_{suffix}" if suffix else mini_id
        
        mini_dir = self.base_dir / mini_name
        mini_dir.mkdir(parents=True, exist_ok=True)
        
        profile = {
            "mini_type": "commit",
            "role": "commit",
            "style": style,
            "tags": ["commit", style, "swarm"],
            "parameters": {
                "temperature": 0.7 if style == "creative" else 0.3,
                "max_tokens": 2048
            },
            "mini_id": mini_id,
            "module": "no_stall_ai.no_stall.mini_services.mini_commit_001:app"
        }
        
        profile_path = mini_dir / "profile.json"
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)
        
        return mini_name
    
    def _create_inspector_mini(self, suffix: str = None) -> str:
        """Inspector Miniを作成"""
        mini_id = f"mini_inspector_{uuid.uuid4().hex[:8]}"
        mini_name = f"{mini_id}_{suffix}" if suffix else mini_id
        
        mini_dir = self.base_dir / mini_name
        mini_dir.mkdir(parents=True, exist_ok=True)
        
        profile = {
            "mini_type": "inspector",
            "role": "inspector",
            "tags": ["inspector", "swarm"],
            "parameters": {
                "temperature": 0.2,
                "max_tokens": 1024
            },
            "mini_id": mini_id,
            "module": "no_stall_ai.no_stall.mini_services.mini_inspector_001:app"
        }
        
        profile_path = mini_dir / "profile.json"
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)
        
        return mini_name
    
    def _create_reviewer_mini(self, suffix: str = None) -> str:
        """Reviewer Miniを作成"""
        mini_id = f"mini_reviewer_{uuid.uuid4().hex[:8]}"
        mini_name = f"{mini_id}_{suffix}" if suffix else mini_id
        
        mini_dir = self.base_dir / mini_name
        mini_dir.mkdir(parents=True, exist_ok=True)
        
        profile = {
            "mini_type": "reviewer",
            "role": "reviewer",
            "tags": ["reviewer", "swarm"],
            "parameters": {
                "temperature": 0.3,
                "max_tokens": 2048
            },
            "mini_id": mini_id,
            "module": "no_stall_ai.no_stall.mini_services.mini_reviewer_001:app"
        }
        
        profile_path = mini_dir / "profile.json"
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)
        
        return mini_name
    
    def _create_optimizer_mini(self, suffix: str = None) -> str:
        """Optimizer Miniを作成"""
        mini_id = f"mini_optimizer_{uuid.uuid4().hex[:8]}"
        mini_name = f"{mini_id}_{suffix}" if suffix else mini_id
        
        mini_dir = self.base_dir / mini_name
        mini_dir.mkdir(parents=True, exist_ok=True)
        
        profile = {
            "mini_type": "optimizer",
            "role": "optimizer",
            "tags": ["optimizer", "swarm"],
            "parameters": {
                "temperature": 0.4,
                "max_tokens": 1536
            },
            "mini_id": mini_id,
            "module": "no_stall_ai.no_stall.mini_services.mini_optimizer_001:app"
        }
        
        profile_path = mini_dir / "profile.json"
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)
        
        return mini_name
