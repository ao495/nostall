"""
factory_batch.py
Factory Batch System v1 - Mini量産ループ

Miniを自動生成→テスト→評価→登録→ELO更新の完全自律サイクルを実現
"""
from __future__ import annotations

import logging
import json
import time
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone

from .factory_batch_optimizer import BatchOptimizer, BatchOptimizerState

logger = logging.getLogger("factory_batch")


class FactoryBatchSystem:
    """
    Factory Batch System v1
    
    Mini量産ループを実行し、生成→テスト→評価→登録→ELO更新までを自動化
    """
    
    def __init__(
        self,
        factory_hub: Any,
        base_dir: Optional[Path] = None,
        batch_size: int = 1,
        interval_seconds: float = 60.0
    ):
        """
        Parameters
        ----------
        factory_hub : Any
            FactoryHubインスタンス
        base_dir : Optional[Path]
            ベースディレクトリ
        batch_size : int
            1回のバッチで生成するMini数（デフォルト: 1）
        interval_seconds : float
            バッチ間の待機時間（秒、デフォルト: 60.0）
        """
        self.factory_hub = factory_hub
        self.base_dir = Path(base_dir) if base_dir else Path(".")
        self.batch_size = batch_size
        self.interval_seconds = interval_seconds
        
        # バッチ実行履歴
        self.batch_history: List[Dict[str, Any]] = []
        
        # 生成されたMiniの記録
        self.generated_minis: List[Dict[str, Any]] = []
        
        # Optimizer（v2）
        self.optimizer: BatchOptimizer = BatchOptimizer()
        self._optimizer_state: BatchOptimizerState = self.optimizer.state
        
        # ログファイルパス
        self.log_dir = self.base_dir / "logs" / "factory_batch"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.log_dir / "batch_log.jsonl"
    
    def generate_mini_template(
        self,
        mini_name: str,
        mini_type: str = "utility",
        description: str = ""
    ) -> Dict[str, Any]:
        """
        Miniテンプレートを生成
        
        Parameters
        ----------
        mini_name : str
            Miniの名前
        mini_type : str
            Miniのタイプ（"utility", "test", "heal"など）
        description : str
            Miniの説明
        
        Returns
        -------
        Dict[str, Any]
            Miniテンプレート情報
        """
        timestamp = datetime.now(timezone.utc).isoformat()
        
        template = {
            "mini_name": mini_name,
            "mini_type": mini_type,
            "description": description,
            "version": "0.1.0",
            "created_at": timestamp,
            "status": "generated",
            "elo_score": 1500.0,  # 初期ELO
            "test_results": None,
            "registration_status": "pending"
        }
        
        logger.info(f"[FactoryBatch] Generated mini template: {mini_name}")
        return template
    
    def run_batch_cycle(self) -> Dict[str, Any]:
        """
        1回のバッチサイクルを実行
        
        Returns
        -------
        Dict[str, Any]
            バッチ実行結果
        """
        start_time = time.time()
        batch_id = f"batch_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        
        logger.info(f"[FactoryBatch] Starting batch cycle: {batch_id}")
        
        results = {
            "batch_id": batch_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "batch_size": self.batch_size,
            "generated_minis": [],
            "test_results": [],
            "elo_updates": [],
            "status": "running"
        }
        
        try:
            # 1. Mini生成
            for i in range(self.batch_size):
                mini_name = f"Mini_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{i}"
                mini_template = self.generate_mini_template(
                    mini_name=mini_name,
                    mini_type="utility",
                    description=f"Auto-generated mini {i+1}/{self.batch_size}"
                )
                
                results["generated_minis"].append(mini_template)
                self.generated_minis.append(mini_template)
            
            # 2. テスト実行（SelfTestMini経由）
            if self.factory_hub and hasattr(self.factory_hub, 'self_test_mini') and self.factory_hub.self_test_mini:
                test_result = self.factory_hub.self_test_mini.run_all_tests()
                results["test_results"].append({
                    "status": test_result.get("status", "unknown"),
                    "success_rate": test_result.get("success_rate", 0.0),
                    "total_tests": test_result.get("total_tests", 0),
                    "passed": test_result.get("passed", 0),
                    "failed": test_result.get("failed", 0)
                })
            
            # 3. ELO評価（RecoveryELOScorer経由）
            elo_rankings = None
            if self.factory_hub:
                try:
                    elo_rankings = self.factory_hub.get_elo_rankings()
                    if elo_rankings and elo_rankings.get("status") == "ok":
                        results["elo_updates"] = elo_rankings.get("rankings", [])
                except Exception as e:
                    logger.warning(f"[FactoryBatch] ELO rankings failed: {e}")
            
            # 4. Optimizerにメトリクスをフィードバック（v2）
            success_rate = 0.0
            avg_time_sec = 0.0
            elo_variance = 0.0
            
            if results["test_results"]:
                last_test = results["test_results"][-1]
                sr = last_test.get("success_rate", 0.0) or 0.0
                # 0-100 の可能性があるため正規化
                if sr > 1.0:
                    sr = sr / 100.0
                success_rate = max(0.0, min(1.0, float(sr)))
            
            exec_ms = (time.time() - start_time) * 1000
            avg_time_sec = exec_ms / 1000.0
            
            # ELO揺らぎは簡易的に0.0（将来、elo_updatesから算出可能）
            if results["elo_updates"]:
                # elo_change の絶対値平均を揺らぎの近似として使用（任意）
                try:
                    changes = [
                        abs(u.get("elo_change", 0.0))
                        for u in results["elo_updates"]
                        if isinstance(u, dict)
                    ]
                    if changes:
                        elo_variance = min(1.0, (sum(changes) / len(changes)) / 100.0)
                except Exception:
                    elo_variance = 0.0
            
            opt_state = self.optimizer.record_metrics(
                success_rate=success_rate,
                avg_time=avg_time_sec,
                elo_variance=elo_variance,
            )
            self.batch_size = opt_state.batch_size
            self.interval_seconds = opt_state.interval_seconds
            self._optimizer_state = opt_state
            
            # 5. 結果をログに記録
            results["status"] = "completed"
            results["completed_at"] = datetime.now(timezone.utc).isoformat()
            results["execution_time_ms"] = exec_ms
            results["optimizer_state"] = self.optimizer.to_dict()
            
            self.batch_history.append(results)
            self._save_batch_log(results)
            
            logger.info(
                f"[FactoryBatch] Batch cycle completed: {batch_id} "
                f"({results['execution_time_ms']:.1f}ms, "
                f"success_rate={success_rate:.2f}, "
                f"batch_size={self.batch_size}, "
                f"interval={self.interval_seconds:.1f}s)"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"[FactoryBatch] Batch cycle failed: {e}", exc_info=True)
            results["status"] = "error"
            results["error"] = str(e)
            results["completed_at"] = datetime.now(timezone.utc).isoformat()
            results["execution_time_ms"] = (time.time() - start_time) * 1000
            
            self.batch_history.append(results)
            self._save_batch_log(results)
            
            return results
    
    def run_continuous_loop(
        self,
        max_iterations: Optional[int] = None,
        stop_on_error: bool = False
    ) -> Dict[str, Any]:
        """
        連続バッチループを実行
        
        Parameters
        ----------
        max_iterations : Optional[int]
            最大反復回数（Noneの場合は無制限）
        stop_on_error : bool
            エラー時に停止するか（デフォルト: False）
        
        Returns
        -------
        Dict[str, Any]
            ループ実行結果
        """
        start_time = time.time()
        loop_id = f"loop_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        
        logger.info(f"[FactoryBatch] Starting continuous loop: {loop_id}")
        
        iteration = 0
        all_results = []
        
        try:
            while True:
                if max_iterations and iteration >= max_iterations:
                    break
                
                iteration += 1
                logger.info(f"[FactoryBatch] Loop iteration {iteration}/{max_iterations or '∞'}")
                
                # バッチサイクル実行
                batch_result = self.run_batch_cycle()
                all_results.append(batch_result)
                
                # エラー時処理
                if batch_result.get("status") == "error" and stop_on_error:
                    logger.warning(f"[FactoryBatch] Stopping loop due to error at iteration {iteration}")
                    break
                
                # 待機（最後の反復以外）
                if not max_iterations or iteration < max_iterations:
                    time.sleep(self.interval_seconds)
            
            result = {
                "loop_id": loop_id,
                "status": "completed",
                "iterations": iteration,
                "max_iterations": max_iterations,
                "batch_results": all_results,
                "total_generated": sum(len(r.get("generated_minis", [])) for r in all_results),
                "total_tested": len([r for r in all_results if r.get("test_results")]),
                "execution_time_ms": (time.time() - start_time) * 1000,
                "completed_at": datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"[FactoryBatch] Continuous loop completed: {loop_id} ({iteration} iterations)")
            return result
            
        except KeyboardInterrupt:
            logger.info(f"[FactoryBatch] Loop interrupted by user")
            return {
                "loop_id": loop_id,
                "status": "interrupted",
                "iterations": iteration,
                "batch_results": all_results,
                "execution_time_ms": (time.time() - start_time) * 1000,
                "completed_at": datetime.now(timezone.utc).isoformat()
            }
        except Exception as e:
            logger.error(f"[FactoryBatch] Loop failed: {e}", exc_info=True)
            return {
                "loop_id": loop_id,
                "status": "error",
                "iterations": iteration,
                "error": str(e),
                "batch_results": all_results,
                "execution_time_ms": (time.time() - start_time) * 1000,
                "completed_at": datetime.now(timezone.utc).isoformat()
            }
    
    def get_batch_status(self) -> Dict[str, Any]:
        """
        バッチシステムの状態を取得
        
        Returns
        -------
        Dict[str, Any]
            状態情報
        """
        return {
            "status": "ok",
            "batch_size": self.batch_size,
            "interval_seconds": self.interval_seconds,
            "total_batches": len(self.batch_history),
            "total_generated": len(self.generated_minis),
            "last_batch": self.batch_history[-1] if self.batch_history else None,
            "generated_minis": self.generated_minis[-10:] if self.generated_minis else [],  # 直近10件
            "optimizer": self.optimizer.to_dict(),
        }
    
    def _save_batch_log(self, result: Dict[str, Any]) -> None:
        """バッチログをJSONL形式で保存"""
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning(f"[FactoryBatch] Failed to save batch log: {e}")

