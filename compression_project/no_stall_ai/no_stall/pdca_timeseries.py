"""
pdca_timeseries.py
時系列PDCA - 過去N件のログを参照してトレンドを分析

PDCAを「点の改善」から「線の改善」に進化させる
"""
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import defaultdict
from datetime import datetime, timedelta

logger = logging.getLogger("pdca_timeseries")


class TimeSeriesAnalyzer:
    """時系列分析エンジン
    
    過去N件のExecution/Evaluation/Improvementログを分析して
    トレンドを抽出し、改善アクションの精度を向上させる
    """
    
    def __init__(self, window_size: int = 10):
        """
        Parameters
        ----------
        window_size : int
            参照する過去のログ件数（デフォルト: 10件）
        """
        self.window_size = window_size
        self.execution_log_path = Path(__file__).parent.parent / "logs" / "pdca" / "execution.jsonl"
        self.evaluation_log_path = Path(__file__).parent.parent / "logs" / "pdca" / "evaluation.jsonl"
        self.improvement_log_path = Path(__file__).parent.parent / "logs" / "pdca" / "improvement.jsonl"
    
    def load_recent_logs(self, n: Optional[int] = None) -> Dict[str, List[Dict[str, Any]]]:
        """最近N件のログを読み込む
        
        Parameters
        ----------
        n : Optional[int]
            読み込む件数（Noneの場合はwindow_sizeを使用）
        
        Returns
        -------
        Dict[str, List[Dict[str, Any]]]
            {
                "execution": [...],
                "evaluation": [...],
                "improvement": [...]
            }
        """
        n = n or self.window_size
        
        logs = {
            "execution": [],
            "evaluation": [],
            "improvement": []
        }
        
        # Executionログ
        if self.execution_log_path.exists():
            lines = self.execution_log_path.read_text(encoding="utf-8").strip().split("\n")
            for line in lines[-n:]:
                if line.strip():
                    try:
                        logs["execution"].append(json.loads(line))
                    except:
                        pass
        
        # Evaluationログ
        if self.evaluation_log_path.exists():
            lines = self.evaluation_log_path.read_text(encoding="utf-8").strip().split("\n")
            for line in lines[-n:]:
                if line.strip():
                    try:
                        logs["evaluation"].append(json.loads(line))
                    except:
                        pass
        
        # Improvementログ
        if self.improvement_log_path.exists():
            lines = self.improvement_log_path.read_text(encoding="utf-8").strip().split("\n")
            for line in lines[-n:]:
                if line.strip():
                    try:
                        logs["improvement"].append(json.loads(line))
                    except:
                        pass
        
        return logs
    
    def analyze_trends(self, logs: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
        """トレンドを分析
        
        Parameters
        ----------
        logs : Dict[str, List[Dict[str, Any]]]
            最近N件のログ
        
        Returns
        -------
        Dict[str, Any]
            トレンド分析結果
        """
        trends = {
            "avg_residual": 0.0,
            "residual_trend": "stable",  # "improving", "degrading", "stable"
            "badpattern_continuity": 0.0,  # 継続的なBADPattern発生率
            "commander_win_rates": {},  # commander_id -> win_rate
            "commander_trends": {},  # commander_id -> "improving" | "degrading" | "stable"
            "mini_role_match_trend": 0.0,  # Mini役割一致度のトレンド
            "response_quality_trend": "stable",  # response品質のトレンド
            "consecutive_failures": 0,  # 連続失敗回数
        }
        
        evaluation_logs = logs.get("evaluation", [])
        execution_logs = logs.get("execution", [])
        improvement_logs = logs.get("improvement", [])
        
        if not evaluation_logs:
            return trends
        
        # 1. 平均residualとトレンド
        residuals = [log.get("residual", 0.0) for log in evaluation_logs if log.get("residual") is not None]
        if residuals:
            trends["avg_residual"] = sum(residuals) / len(residuals)
            
            # 前半と後半で比較してトレンドを判定
            if len(residuals) >= 4:
                first_half = sum(residuals[:len(residuals)//2]) / (len(residuals)//2)
                second_half = sum(residuals[len(residuals)//2:]) / (len(residuals) - len(residuals)//2)
                
                if second_half < first_half * 0.9:
                    trends["residual_trend"] = "improving"
                elif second_half > first_half * 1.1:
                    trends["residual_trend"] = "degrading"
                else:
                    trends["residual_trend"] = "stable"
        
        # 2. 継続的BADPatternチェック
        badpattern_count = sum(
            1 for log in improvement_logs
            for action in log.get("actions", [])
            if action.get("type") == "bad_pattern_penalty"
        )
        if improvement_logs:
            trends["badpattern_continuity"] = badpattern_count / len(improvement_logs)
        
        # 3. Commanderごとの勝率推移
        commander_wins = defaultdict(int)
        commander_total = defaultdict(int)
        
        for log in execution_logs:
            commander = log.get("commander_id", "unknown")
            winner = log.get("winner", "unknown")
            commander_total[commander] += 1
            if commander == winner:
                commander_wins[commander] += 1
        
        for commander in commander_total:
            if commander_total[commander] > 0:
                trends["commander_win_rates"][commander] = commander_wins[commander] / commander_total[commander]
        
        # Commanderのトレンド（最近の評価スコアで判定）
        commander_scores = defaultdict(list)
        for log in evaluation_logs:
            commander = log.get("commander_id", "unknown")
            score = log.get("score", 0.0)
            commander_scores[commander].append(score)
        
        for commander, scores in commander_scores.items():
            if len(scores) >= 4:
                first_half = sum(scores[:len(scores)//2]) / (len(scores)//2)
                second_half = sum(scores[len(scores)//2:]) / (len(scores) - len(scores)//2)
                
                if second_half > first_half * 1.1:
                    trends["commander_trends"][commander] = "improving"
                elif second_half < first_half * 0.9:
                    trends["commander_trends"][commander] = "degrading"
                else:
                    trends["commander_trends"][commander] = "stable"
        
        # 4. Mini役割一致度のトレンド
        role_match_scores = [
            log.get("route_role_match_score", 1.0)
            for log in evaluation_logs
            if log.get("route_role_match_score") is not None
        ]
        if role_match_scores:
            trends["mini_role_match_trend"] = sum(role_match_scores) / len(role_match_scores)
        
        # 5. response_qualityのトレンド
        response_qualities = [log.get("response_quality", "unknown") for log in evaluation_logs]
        if response_qualities:
            recent_qualities = response_qualities[-min(5, len(response_qualities)):]
            good_count = sum(1 for q in recent_qualities if q == "good")
            bad_count = sum(1 for q in recent_qualities if q == "bad")
            
            if good_count > bad_count * 1.5:
                trends["response_quality_trend"] = "improving"
            elif bad_count > good_count * 1.5:
                trends["response_quality_trend"] = "degrading"
            else:
                trends["response_quality_trend"] = "stable"
        
        # 6. 連続失敗回数
        consecutive_failures = 0
        for log in reversed(evaluation_logs):
            if log.get("anomaly", False) or log.get("response_quality") == "bad":
                consecutive_failures += 1
            else:
                break
        trends["consecutive_failures"] = consecutive_failures
        
        return trends
    
    def get_adjustment_multiplier(self, trends: Dict[str, Any]) -> float:
        """トレンドに基づいて改善アクションの調整倍率を計算
        
        Parameters
        ----------
        trends : Dict[str, Any]
            トレンド分析結果
        
        Returns
        -------
        float
            調整倍率（1.0が基準、大きいほど強めに調整）
        """
        multiplier = 1.0
        
        # 連続失敗が多い場合 → 強めに調整
        if trends["consecutive_failures"] >= 3:
            multiplier *= 1.5
        elif trends["consecutive_failures"] >= 2:
            multiplier *= 1.2
        
        # residualが悪化傾向 → 強めに調整
        if trends["residual_trend"] == "degrading":
            multiplier *= 1.3
        
        # BADPatternが継続的に発生 → 強めに調整
        if trends["badpattern_continuity"] > 0.5:
            multiplier *= 1.4
        
        # response品質が悪化傾向 → 強めに調整
        if trends["response_quality_trend"] == "degrading":
            multiplier *= 1.2
        
        # 改善傾向の場合は控えめに調整（過剰反応を防ぐ）
        if trends["residual_trend"] == "improving" and trends["response_quality_trend"] == "improving":
            multiplier *= 0.8
        
        return multiplier
    
    def get_commander_adjustment(self, commander_id: str, trends: Dict[str, Any]) -> float:
        """特定のCommanderに対する調整倍率
        
        Parameters
        ----------
        commander_id : str
            Commander ID
        trends : Dict[str, Any]
            トレンド分析結果
        
        Returns
        -------
        float
            Commander固有の調整倍率
        """
        multiplier = 1.0
        
        # Commanderのトレンドを考慮
        commander_trend = trends["commander_trends"].get(commander_id, "stable")
        if commander_trend == "degrading":
            multiplier *= 1.2  # 悪化傾向のCommanderは強めに調整
        elif commander_trend == "improving":
            multiplier *= 0.9  # 改善傾向のCommanderは控えめに
        
        # 勝率が低い場合
        win_rate = trends["commander_win_rates"].get(commander_id, 0.5)
        if win_rate < 0.3:
            multiplier *= 1.3  # 勝率が低いCommanderは強めに調整
        
        return multiplier



