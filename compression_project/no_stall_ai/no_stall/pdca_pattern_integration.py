"""
pdca_pattern_integration.py
PDCAとPattern Registryの統合

PDCAの評価結果からパターンを自動抽出・登録し、ルーティングに反映
"""
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import defaultdict
from datetime import datetime

logger = logging.getLogger("pdca_pattern_integration")


class PDCAPatternIntegrator:
    """PDCAとPattern Registryを統合するクラス
    
    Evaluation/Improvementの結果からパターンを自動抽出し、
    Pattern Registryに登録してルーティングに反映させる
    """
    
    def __init__(self):
        self.pattern_registry = None
        self.timeseries_analyzer = None
        self._load_dependencies()
    
    def _load_dependencies(self):
        """依存関係をロード"""
        try:
            from .pattern_registry import PatternRegistry
            self.pattern_registry = PatternRegistry()
            logger.info("[PDCAPatternIntegrator] Pattern Registry loaded")
        except ImportError:
            logger.warning("[PDCAPatternIntegrator] Pattern Registry not available")
        except Exception as e:
            logger.error(f"[PDCAPatternIntegrator] Failed to load Pattern Registry: {e}")
        
        try:
            from .pdca_timeseries import TimeSeriesAnalyzer
            self.timeseries_analyzer = TimeSeriesAnalyzer(window_size=10)
            logger.info("[PDCAPatternIntegrator] TimeSeriesAnalyzer loaded")
        except ImportError:
            logger.warning("[PDCAPatternIntegrator] TimeSeriesAnalyzer not available")
        except Exception as e:
            logger.error(f"[PDCAPatternIntegrator] Failed to load TimeSeriesAnalyzer: {e}")
    
    def extract_success_patterns(self, execution_logs: List[Dict], evaluation_logs: List[Dict], n: int = 10) -> List[Dict[str, Any]]:
        """過去N件から成功パターンを自動抽出
        
        Parameters
        ----------
        execution_logs : List[Dict]
            Executionログ
        evaluation_logs : List[Dict]
            Evaluationログ
        n : int
            参照する件数
        
        Returns
        -------
        List[Dict[str, Any]]
            抽出された成功パターンのリスト
        """
        if not self.pattern_registry:
            return []
        
        success_patterns = []
        
        # 評価スコアが高い（>0.7）かつ異常がないログを抽出
        recent_execution = execution_logs[-n:] if len(execution_logs) >= n else execution_logs
        recent_evaluation = evaluation_logs[-n:] if len(evaluation_logs) >= n else evaluation_logs
        
        # task_idでマッチング
        eval_by_task = {log.get("task_id"): log for log in recent_evaluation}
        
        for exec_log in recent_execution:
            task_id = exec_log.get("task_id")
            eval_log = eval_by_task.get(task_id)
            
            if not eval_log:
                continue
            
            score = eval_log.get("score", 0.0)
            anomaly = eval_log.get("anomaly", False)
            response_quality = eval_log.get("response_quality", "unknown")
            residual_quality = eval_log.get("residual_quality", "unknown")
            op = exec_log.get("op", "unknown")
            
            # Clarify専用の成功条件（大幅緩和）
            is_clarify = op == "clarify"
            
            if is_clarify:
                # Clarifyの場合は成功条件を大幅に緩和
                # 1. score > 0.1（0.3からさらに緩和）
                # 2. anomaly は無視
                # 3. response_quality は無視
                # 4. residual_quality は無視（scoreが低くても成功扱い）
                is_success = score > 0.1
            else:
                # 通常の成功条件
                # 1. score > 0.3
                # 2. residual_quality = "good"（residualが低い = 良い判断）
                # 3. response_quality = "bad"でも、residual_quality="good"なら成功扱い
                is_success = (
                    score > 0.3 and
                    residual_quality == "good"
                )
            
            if is_success:
                route = exec_log.get("route", [])
                commander = exec_log.get("commander_id", "unknown")
                op = exec_log.get("op", "unknown")
                
                # パターンシーケンスを構築
                step_sequence = []
                if op:
                    step_sequence.append(op)
                if route:
                    step_sequence.extend([r.replace("Mini", "").lower() for r in route if isinstance(r, str)])
                
                if step_sequence:
                    success_patterns.append({
                        "step_sequence": step_sequence,
                        "commander": commander,
                        "op": op,
                        "score": score,
                        "residual": eval_log.get("residual", 0.0),
                        "route_role_match_score": eval_log.get("route_role_match_score", 1.0),
                        "task_id": task_id,
                    })
        
        return success_patterns
    
    def extract_bad_patterns(self, execution_logs: List[Dict], evaluation_logs: List[Dict], improvement_logs: List[Dict], n: int = 10) -> List[Dict[str, Any]]:
        """過去N件からBADPatternを自動抽出
        
        Parameters
        ----------
        execution_logs : List[Dict]
            Executionログ
        evaluation_logs : List[Dict]
            Evaluationログ
        improvement_logs : List[Dict]
            Improvementログ
        n : int
            参照する件数
        
        Returns
        -------
        List[Dict[str, Any]]
            抽出されたBADPatternのリスト
        """
        if not self.pattern_registry:
            return []
        
        bad_patterns = []
        
        recent_execution = execution_logs[-n:] if len(execution_logs) >= n else execution_logs
        recent_evaluation = evaluation_logs[-n:] if len(evaluation_logs) >= n else evaluation_logs
        recent_improvement = improvement_logs[-n:] if len(improvement_logs) >= n else improvement_logs
        
        # task_idでマッチング
        eval_by_task = {log.get("task_id"): log for log in recent_evaluation}
        improvement_by_task = {log.get("task_id"): log for log in recent_improvement}
        
        for exec_log in recent_execution:
            task_id = exec_log.get("task_id")
            eval_log = eval_by_task.get(task_id)
            improvement_log = improvement_by_task.get(task_id)
            
            if not eval_log:
                continue
            
            # BADPatternの条件: anomaly = True または score < 0.5 または bad_pattern_penaltyがある
            is_bad = (
                eval_log.get("anomaly", False) or
                eval_log.get("score", 0.0) < 0.5 or
                (improvement_log and any(
                    action.get("type") == "bad_pattern_penalty"
                    for action in improvement_log.get("actions", [])
                ))
            )
            
            if is_bad:
                route = exec_log.get("route", [])
                commander = exec_log.get("commander_id", "unknown")
                op = exec_log.get("op", "unknown")
                action = eval_log.get("action", "")
                
                # パターンシーケンスを構築
                step_sequence = []
                if op:
                    step_sequence.append(op)
                if route:
                    step_sequence.extend([r.replace("Mini", "").lower() for r in route if isinstance(r, str)])
                if action and action != "fallback_natural":
                    step_sequence.append(action)
                
                if step_sequence:
                    bad_patterns.append({
                        "step_sequence": step_sequence,
                        "commander": commander,
                        "op": op,
                        "action": action,
                        "score": eval_log.get("score", 0.0),
                        "anomaly": eval_log.get("anomaly", False),
                        "task_id": task_id,
                    })
        
        return bad_patterns
    
    def register_patterns_from_pdca(self, execution_logs: List[Dict], evaluation_logs: List[Dict], improvement_logs: List[Dict]) -> Dict[str, Any]:
        """PDCAログからパターンを抽出してPattern Registryに登録
        
        Parameters
        ----------
        execution_logs : List[Dict]
            Executionログ
        evaluation_logs : List[Dict]
            Evaluationログ
        improvement_logs : List[Dict]
            Improvementログ
        
        Returns
        -------
        Dict[str, Any]
            登録結果
        """
        if not self.pattern_registry:
            return {"status": "error", "message": "Pattern Registry not available"}
        
        # 成功パターンを抽出（全ログを参照）
        success_patterns = self.extract_success_patterns(execution_logs, evaluation_logs, n=len(execution_logs))
        logger.info(f"[PDCAPattern] Extracted {len(success_patterns)} success patterns")
        if success_patterns:
            for i, p in enumerate(success_patterns[:3], 1):
                logger.info(f"[PDCAPattern] Success pattern {i}: {p['step_sequence']} (score={p['score']:.3f}, commander={p['commander']})")
        
        # BADPatternを抽出（全ログを参照）
        bad_patterns = self.extract_bad_patterns(execution_logs, evaluation_logs, improvement_logs, n=len(execution_logs))
        logger.info(f"[PDCAPattern] Extracted {len(bad_patterns)} bad patterns")
        
        registered_good = []
        registered_bad = []
        
        # 成功パターンを登録（強制登録版：BADPatternと絶対に統合しない）
        # この関数は成功パターン専用で、確実にGoodPatternとして登録する
        def _register_success_pattern_force(cand):
            """成功パターンを正規登録ルートで登録（force = 評価を省略しない登録）"""
            step_seq = cand["step_sequence"]
            if not step_seq or len(step_seq) < 1:
                return None
            
            # [success] suffix付きで独立登録
            success_step_sequence = step_seq + ["[success]"]
            
            logger.info(f"[PDCAPattern] Registering success pattern via register_pattern: {success_step_sequence} (score={cand['score']:.3f}, commander={cand['commander']})")
            
            # 正規登録ルート（register_pattern）を使用
            # 評価（Clarify優遇・閾値判定）はregister_pattern内で一元管理
            pattern_hash = self.pattern_registry.register_pattern(
                step_sequence=success_step_sequence,
                success_rate=cand["score"],  # 元のscoreを保持
                avg_duration_ms=0.0,
                avg_confidence=cand.get("route_role_match_score", 1.0),
                execution_count=1,
                metadata={
                    "commander": cand["commander"],
                    "op": cand["op"],
                    "source": "pdca_auto_extraction_success_force",
                    "extracted_at": datetime.utcnow().isoformat(),
                    "original_sequence": step_seq,  # 元のシーケンスを保存
                }
            )
            
            logger.info(f"[PDCAPattern] Success pattern registered via register_pattern: {pattern_hash[:16]}... (success_rate={cand['score']:.3f})")
            return pattern_hash
        
        # 成功パターンを強制登録
        logger.info(f"[PDCAPattern] Registering {len(success_patterns)} success patterns (force mode)")
        logger.info(f"[PDCAPattern] Registry before insert: {len(self.pattern_registry.patterns)} patterns")
        
        for pattern in success_patterns:
            pattern_hash = _register_success_pattern_force(pattern)
            if pattern_hash:
                registered_pattern = self.pattern_registry.patterns.get(pattern_hash)
                if registered_pattern and registered_pattern.get("is_good_pattern", False):
                    registered_good.append({
                        "pattern_hash": pattern_hash,
                        "step_sequence": registered_pattern.get("step_sequence", []),
                        "commander": pattern["commander"],
                        "success_rate": registered_pattern.get("success_rate", 0.0),
                    })
        
        # 強制的に保存（登録されたパターンを確実に保存）
        logger.info(f"[PDCAPattern] Registry after insert: {len(self.pattern_registry.patterns)} patterns")
        logger.info(f"[PDCAPattern] Registered {len(registered_good)} good patterns (force mode)")
        self.pattern_registry._save()
        logger.info(f"[PDCAPattern] Pattern registry saved to {self.pattern_registry.registry_file}")
        
        # BADPatternを記録（Pattern RegistryのBADPattern機能を使用）
        # 注: Pattern RegistryにBADPattern機能がない場合は、メタデータとして記録
        for pattern in bad_patterns:
            step_sequence = pattern["step_sequence"]
            if len(step_sequence) >= 1:
                # BADPatternはパターンとして登録するが、is_good_pattern=Falseとしてマーク
                pattern_hash = self.pattern_registry.register_pattern(
                    step_sequence=step_sequence,
                    success_rate=pattern["score"],  # 低いスコア
                    avg_duration_ms=0.0,
                    avg_confidence=0.0,
                    execution_count=1,
                    metadata={
                        "commander": pattern["commander"],
                        "op": pattern["op"],
                        "action": pattern["action"],
                        "is_bad_pattern": True,
                        "source": "pdca_auto_extraction",
                        "extracted_at": datetime.utcnow().isoformat(),
                    }
                )
                
                registered_bad.append({
                    "pattern_hash": pattern_hash,
                    "step_sequence": step_sequence,
                    "commander": pattern["commander"],
                })
        
        logger.info(
            f"[PDCAPatternIntegrator] Registered {len(registered_good)} good patterns "
            f"and {len(registered_bad)} bad patterns from PDCA logs"
        )
        
        return {
            "status": "ok",
            "registered_good": len(registered_good),
            "registered_bad": len(registered_bad),
            "good_patterns": registered_good,
            "bad_patterns": registered_bad,
        }
    
    def get_commander_skill_curves(self, execution_logs: List[Dict], evaluation_logs: List[Dict]) -> Dict[str, Dict[str, float]]:
        """Commanderごとのスキル曲線を計算
        
        Parameters
        ----------
        execution_logs : List[Dict]
            Executionログ
        evaluation_logs : List[Dict]
            Evaluationログ
        
        Returns
        -------
        Dict[str, Dict[str, float]]
            commander_id -> {op -> success_rate}
        """
        skill_curves = defaultdict(lambda: defaultdict(lambda: {"success_count": 0, "total_count": 0}))
        
        eval_by_task = {log.get("task_id"): log for log in evaluation_logs}
        
        for exec_log in execution_logs:
            task_id = exec_log.get("task_id")
            commander = exec_log.get("commander_id", "unknown")
            op = exec_log.get("op", "unknown")
            eval_log = eval_by_task.get(task_id)
            
            if not eval_log:
                continue
            
            skill_curves[commander][op]["total_count"] += 1
            
            # 成功判定: score > 0.7 かつ anomaly = False
            if eval_log.get("score", 0.0) > 0.7 and not eval_log.get("anomaly", False):
                skill_curves[commander][op]["success_count"] += 1
        
        # 成功率を計算
        result = {}
        for commander, ops in skill_curves.items():
            result[commander] = {}
            for op, stats in ops.items():
                if stats["total_count"] > 0:
                    result[commander][op] = stats["success_count"] / stats["total_count"]
                else:
                    result[commander][op] = 0.0
        
        return result

