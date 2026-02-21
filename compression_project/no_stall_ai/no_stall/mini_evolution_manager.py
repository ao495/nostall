"""
mini_evolution_manager.py
Mini自動生成＋淘汰アルゴリズム

アリの進化を模倣したMiniの自動生成・淘汰システム
- パフォーマンス追跡
- 自動淘汰（低性能Miniの削除）
- 自動生成（高性能パターンの複製）
- 遺伝的アルゴリズム的アプローチ
"""

import json
import time
import random
import statistics
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import logging

logger = logging.getLogger("mini_evolution")


BASE_REPLICATION_RATE = float(os.environ.get("NOSTALL_BASE_REPLICATION_RATE", "0.28"))
BASE_RETIRE_RATE = float(os.environ.get("NOSTALL_BASE_RETIRE_RATE", "0.12"))


def _load_kernel_snapshot() -> Dict[str, Any]:
    """Load latest kernel recommendation/state for mutation guidance."""
    try:
        from no_stall_ai.no_stall.map_kernel.map_kernel_recommender import get_latest_recommendation
        from no_stall_ai.no_stall.map_kernel.map_kernel_state_manager import load_state

        rec = get_latest_recommendation() or {}
        state = load_state()
        return {
            "law_bias": dict((rec or {}).get("law_bias", {}) or {}),
            "constraints": dict((rec or {}).get("constraints", {}) or {}),
            "rules": list((state or {}).get("rules", []) or []),
            "explore_stabilize_ratio": dict((state or {}).get("explore_stabilize_ratio", {}) or {}),
        }
    except Exception:
        return {"law_bias": {}, "constraints": {}, "rules": [], "explore_stabilize_ratio": {}}


def _apply_kernel_mutation_rate_bias(base_rate: float, law_bias: Dict[str, float]) -> float:
    """Apply safe ±20% mutation-rate bias from kernel laws."""
    rate = float(base_rate)
    consistency = max(0.0, float((law_bias or {}).get("consistency_law", 0.0)))
    drift_corr = max(0.0, float((law_bias or {}).get("drift_correction_law", 0.0)))
    rate *= (1.0 - 0.2 * consistency)
    rate *= (1.0 + 0.2 * drift_corr)
    return max(0.0001, min(rate, 1.0))


def _skip_forbidden_mutation(kernel_constraints: Dict[str, Any], mutation_target: str) -> bool:
    forbidden = (kernel_constraints or {}).get("forbidden_modes", [])
    if not isinstance(forbidden, list):
        return False
    return str(mutation_target) in {str(x) for x in forbidden}


def _apply_kernel_direction_bias(
    choice_options: List[str],
    kernel_rules: List[Dict[str, Any]],
) -> List[Tuple[str, float]]:
    """Apply very small (+5%) directional bias from kernel rules."""
    if not choice_options:
        return []
    if not isinstance(kernel_rules, list) or not kernel_rules:
        return [(opt, 1.0) for opt in choice_options]

    stabilize_hint = False
    for rule in kernel_rules:
        then = rule.get("then", {}) if isinstance(rule, dict) else {}
        if isinstance(then, dict) and str(then.get("next_mode", "")) == "stabilize":
            stabilize_hint = True
            break

    out: List[Tuple[str, float]] = []
    for opt in choice_options:
        w = 1.0
        if stabilize_hint and str(opt) in {"precise", "structural"}:
            w += 0.05
        out.append((opt, w))
    return out


def _weighted_random_choice(options: List[Tuple[str, float]]) -> str:
    if not options:
        return ""
    total = sum(max(0.0, float(w)) for _, w in options)
    if total <= 0.0:
        return options[0][0]
    r = random.random() * total
    acc = 0.0
    for value, w in options:
        acc += max(0.0, float(w))
        if r <= acc:
            return value
    return options[-1][0]


def _role_mutation_multiplier(role: str) -> float:
    key = str(role or "").strip().lower()
    if key == "explorer":
        return 1.20
    if key == "stabilizer":
        return 0.80
    return 1.00


def _replication_params_for_role(role: str) -> Tuple[List[str], List[int]]:
    key = str(role or "").strip().lower()
    if key == "stabilizer":
        return (["precise", "structural", "contextual"], [0, 1])
    if key == "evaluator":
        return (["contextual", "reasoning", "structural"], [1, 3])
    # explorer
    return (["precise", "contextual", "reasoning", "structural"], [0, 1, 3])


class MiniEvolutionManager:
    """
    Mini進化管理マネージャー
    
    パフォーマンスに基づいてMiniを自動生成・淘汰する
    """
    
    def __init__(self, metrics_file: Optional[Path] = None):
        """
        初期化
        
        Parameters
        ----------
        metrics_file : Path, optional
            メトリクス保存ファイルのパス
        """
        if metrics_file is None:
            metrics_file = Path(__file__).parent.parent / "logs" / "mini_metrics.jsonl"
        self.metrics_file = Path(metrics_file)
        self.metrics_file.parent.mkdir(parents=True, exist_ok=True)
        
        # メトリクスキャッシュ
        self.metrics_cache: Dict[str, List[Dict]] = defaultdict(list)
        
        # 淘汰設定
        self.evolution_config = {
            "performance_window_hours": 24,  # 評価期間（時間）
            "min_tasks": 10,  # 最低タスク数（これ以下は評価対象外）
            "bottom_percentile": int(max(1, min(100, round(BASE_RETIRE_RATE * 100)))),  # 下位何%を淘汰対象にするか
            "top_percentile": 10,  # 上位何%を複製対象にするか
            "replication_rate": max(0.01, min(1.0, BASE_REPLICATION_RATE)),  # 複製率（淘汰数の何倍を生成するか）
        }
        
        logger.info("MiniEvolutionManager initialized")
    
    def record_metric(
        self,
        mini_id: str,
        task_type: str,
        success: bool,
        latency_ms: float,
        quality_score: Optional[float] = None,
    ):
        """
        メトリクスを記録
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        task_type : str
            タスクタイプ（clarify, commit, etc.）
        success : bool
            成功したかどうか
        latency_ms : float
            レイテンシ（ミリ秒）
        quality_score : float, optional
            品質スコア（0.0-1.0）
        """
        metric = {
            "timestamp": datetime.now().isoformat(),
            "mini_id": mini_id,
            "task_type": task_type,
            "success": success,
            "latency_ms": latency_ms,
            "quality_score": quality_score,
        }
        
        # ファイルに追記
        with open(self.metrics_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(metric, ensure_ascii=False) + "\n")
        
        # キャッシュに追加
        self.metrics_cache[mini_id].append(metric)
        
        # キャッシュサイズ制限（最新1000件まで）
        if len(self.metrics_cache[mini_id]) > 1000:
            self.metrics_cache[mini_id] = self.metrics_cache[mini_id][-1000:]
    
    def load_metrics(self, hours: int = 24) -> Dict[str, List[Dict]]:
        """
        メトリクスを読み込む
        
        Parameters
        ----------
        hours : int
            過去何時間分を読み込むか
        
        Returns
        -------
        Dict[str, List[Dict]]
            Mini IDをキーとしたメトリクスリスト
        """
        cutoff_time = datetime.now() - timedelta(hours=hours)
        metrics: Dict[str, List[Dict]] = defaultdict(list)
        
        if not self.metrics_file.exists():
            return metrics
        
        try:
            with open(self.metrics_file, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    metric = json.loads(line)
                    metric_time = datetime.fromisoformat(metric["timestamp"])
                    if metric_time >= cutoff_time:
                        metrics[metric["mini_id"]].append(metric)
        except Exception as e:
            logger.error(f"Failed to load metrics: {e}")
        
        return metrics
    
    def calculate_performance_score(self, metrics: List[Dict]) -> float:
        """
        パフォーマンススコアを計算
        
        Parameters
        ----------
        metrics : List[Dict]
            メトリクスリスト
        
        Returns
        -------
        float
            パフォーマンススコア（0.0-1.0、高いほど良い）
        """
        if not metrics:
            return 0.0
        
        # 成功率
        success_count = sum(1 for m in metrics if m.get("success", False))
        success_rate = success_count / len(metrics)
        
        # 平均レイテンシ（低いほど良い）
        latencies = [m.get("latency_ms", 1000) for m in metrics]
        avg_latency = statistics.mean(latencies)
        # レイテンシスコア（100msを1.0、1000msを0.0とする）
        latency_score = max(0.0, min(1.0, 1.0 - (avg_latency - 100) / 900))
        
        # 品質スコア（平均）
        quality_scores = [m.get("quality_score", 0.5) for m in metrics if m.get("quality_score") is not None]
        quality_score = statistics.mean(quality_scores) if quality_scores else 0.5
        
        # 総合スコア（重み付き平均）
        # 成功率: 40%, レイテンシ: 30%, 品質: 30%
        total_score = (
            success_rate * 0.4 +
            latency_score * 0.3 +
            quality_score * 0.3
        )
        
        return total_score
    
    def analyze_performance(self, hours: int = 24) -> Dict[str, Dict]:
        """
        パフォーマンスを分析
        
        Parameters
        ----------
        hours : int
            過去何時間分を分析するか
        
        Returns
        -------
        Dict[str, Dict]
            Mini IDをキーとした分析結果
        """
        metrics = self.load_metrics(hours)
        results = {}
        
        for mini_id, mini_metrics in metrics.items():
            if len(mini_metrics) < self.evolution_config["min_tasks"]:
                continue  # タスク数が少ない場合は評価対象外
            
            score = self.calculate_performance_score(mini_metrics)
            
            success_count = sum(1 for m in mini_metrics if m.get("success", False))
            avg_latency = statistics.mean([m.get("latency_ms", 1000) for m in mini_metrics])
            quality_scores = [m.get("quality_score", 0.5) for m in mini_metrics if m.get("quality_score") is not None]
            avg_quality = statistics.mean(quality_scores) if quality_scores else 0.5
            
            results[mini_id] = {
                "score": score,
                "task_count": len(mini_metrics),
                "success_rate": success_count / len(mini_metrics),
                "avg_latency_ms": avg_latency,
                "avg_quality": avg_quality,
            }
        
        return results
    
    def get_candidates_for_elimination(self, hours: int = 24) -> List[str]:
        """
        淘汰候補を取得
        
        Parameters
        ----------
        hours : int
            過去何時間分を評価するか
        
        Returns
        -------
        List[str]
            淘汰候補のMini IDリスト
        """
        performance = self.analyze_performance(hours)
        
        if not performance:
            return []
        
        # スコアでソート
        sorted_minis = sorted(performance.items(), key=lambda x: x[1]["score"])
        
        # 下位N%を淘汰候補に
        bottom_count = max(1, int(len(sorted_minis) * self.evolution_config["bottom_percentile"] / 100))
        candidates = [mini_id for mini_id, _ in sorted_minis[:bottom_count]]
        
        logger.info(f"Found {len(candidates)} candidates for elimination")
        return candidates
    
    def get_candidates_for_replication(self, hours: int = 24) -> List[str]:
        """
        複製候補を取得
        
        Parameters
        ----------
        hours : int
            過去何時間分を評価するか
        
        Returns
        -------
        List[str]
            複製候補のMini IDリスト
        """
        performance = self.analyze_performance(hours)
        
        if not performance:
            return []
        
        # スコアでソート（降順）
        sorted_minis = sorted(performance.items(), key=lambda x: x[1]["score"], reverse=True)
        
        # 上位N%を複製候補に
        top_count = max(1, int(len(sorted_minis) * self.evolution_config["top_percentile"] / 100))
        candidates = [mini_id for mini_id, _ in sorted_minis[:top_count]]
        
        logger.info(f"Found {len(candidates)} candidates for replication")
        return candidates
    
    def evolve_swarm(
        self,
        swarm_manager,
        hours: int = 24,
    ) -> Dict[str, Any]:
        """
        スワームを進化させる（淘汰＋複製）
        
        Parameters
        ----------
        swarm_manager : MiniSwarmManager
            SwarmManagerインスタンス
        hours : int
            過去何時間分を評価するか
        
        Returns
        -------
        Dict[str, Any]
            進化結果（eliminated, replicated）
        """
        # 淘汰候補を取得
        elimination_candidates = self.get_candidates_for_elimination(hours)

        # 複製候補を取得
        replication_candidates = self.get_candidates_for_replication(hours)
        kernel_snapshot = _load_kernel_snapshot()
        law_bias = dict(kernel_snapshot.get("law_bias", {}) or {})
        kernel_constraints = dict(kernel_snapshot.get("constraints", {}) or {})
        kernel_rules = list(kernel_snapshot.get("rules", []) or [])
        ratio = dict(kernel_snapshot.get("explore_stabilize_ratio", {}) or {})
        explore_ratio = float(ratio.get("explore", 0.5))
        explore_ratio = max(0.1, min(0.9, explore_ratio))
        effective_replication_rate = _apply_kernel_mutation_rate_bias(
            float(self.evolution_config["replication_rate"]),
            law_bias,
        )
        effective_replication_rate = max(0.0001, min(1.0, effective_replication_rate * explore_ratio))
        role_cycle = ["explorer", "stabilizer", "evaluator"]

        result = {
            "eliminated": [],
            "replicated": [],
            "elimination_count": len(elimination_candidates),
            "replication_count": 0,
            "kernel_mutation_rate": effective_replication_rate,
            "explore_ratio": explore_ratio,
        }
        
        # 淘汰実行（実際の削除は呼び出し側で実装）
        result["eliminated"] = elimination_candidates
        
        # 複製実行
        replication_count = int(len(elimination_candidates) * effective_replication_rate)
        replication_count = min(replication_count, len(replication_candidates))
        
        for i in range(replication_count):
            if i >= len(replication_candidates):
                break
            
            # 複製対象のMini情報を取得
            # （実際の実装では、profile.jsonを読み込んで複製）
            candidate_id = replication_candidates[i]
            # ここでは簡易的に、新しいMiniを作成
            # （実際には、元のMiniの設定をベースに変異を加える）
            
            # 簡易実装：clarify miniを複製
            mini_role = role_cycle[i % len(role_cycle)]
            role_mutation_rate = max(
                0.0001,
                min(1.0, effective_replication_rate * _role_mutation_multiplier(mini_role)),
            )
            style_options, depth_candidates = _replication_params_for_role(mini_role)
            style_options = [
                s for s in style_options if not _skip_forbidden_mutation(kernel_constraints, s)
            ] or ["precise", "contextual", "reasoning", "structural"]
            style = _weighted_random_choice(_apply_kernel_direction_bias(style_options, kernel_rules))
            depth_options = [
                d for d in depth_candidates if not _skip_forbidden_mutation(kernel_constraints, f"depth:{d}")
            ] or depth_candidates
            depth = random.choice(depth_options)
            try:
                mini_name = swarm_manager._create_clarify_mini(
                    style=style,
                    depth=depth,
                    suffix=f"evolved_{i}_{int(time.time())}",
                    role=mini_role,
                )
            except TypeError:
                mini_name = swarm_manager._create_clarify_mini(
                    style=style,
                    depth=depth,
                    suffix=f"evolved_{i}_{int(time.time())}",
                )
            result["replicated"].append(mini_name)
            result.setdefault("role_mutation_rates", {})[mini_role] = role_mutation_rate

        result["replication_count"] = len(result["replicated"])
        
        logger.info(
            f"Evolution completed: "
            f"eliminated={result['elimination_count']}, "
            f"replicated={result['replication_count']}"
        )
        
        return result
